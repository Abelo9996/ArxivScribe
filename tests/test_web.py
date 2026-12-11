"""Exercise the web entry point with an empty working directory and no credentials."""
from contextlib import contextmanager
import json
import os
import sqlite3
import shutil
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import pytest


@contextmanager
def installed_server(tmp_path, fixture_path=None, subscribe=False):
    cli = shutil.which("arxivscribe", path=os.path.dirname(sys.executable))
    assert cli, "Install the project before running the tests"
    env = {k: v for k, v in os.environ.items()
           if k not in {"OPENAI_API_KEY", "HUGGINGFACE_API_KEY", "SMTP_USER", "SMTP_PASS", "PYTHONPATH"}}
    if fixture_path:
        env["PYTHONPATH"] = str(fixture_path)
    if subscribe:
        subprocess.run([cli, "subscribe", "attention"], cwd=tmp_path, env=env, check=True)
    # Let the OS select a free port. Uvicorn writes its actual address on startup.
    log = tmp_path / "server.log"
    with log.open("w") as stream:
        server = subprocess.Popen([cli, "serve", "--no-open", "--port", "0"],
                                  cwd=tmp_path, env=env, stdout=stream, stderr=stream)
    try:
        for _ in range(200):
            lines = log.read_text().splitlines()
            address = next((line.split("Uvicorn running on ")[1].split()[0]
                            for line in lines if "Uvicorn running on " in line), None)
            if address:
                break
            assert server.poll() is None, log.read_text()
            time.sleep(0.1)
        else:
            raise AssertionError(log.read_text())
        yield address
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_installed_web_app(tmp_path):
    with installed_server(tmp_path, subscribe=True) as address:
        with urlopen(address, timeout=5) as response:
            page = response.read().decode()
        assert "<title>ArxivScribe</title>" in page
        assert "attention" in page
        for path in ("/static/css/style.css", "/static/js/app.js"):
            with urlopen(address + path, timeout=5) as response:
                assert response.status == 200 and response.read()


def test_bookmark_live_results(tmp_path):
    # Supply just the remote lookup. The installed app still uses real SQLite and HTTP.
    fixture = tmp_path / "feed"
    fixture.mkdir()
    (fixture / "sitecustomize.py").write_text(
        'from arxivscribe.arxiv.fetcher import ArxivFetcher\n'
        'async def by_id(self, paper_id):\n'
        '    if paper_id in ("9999.00001v1", "math/9900001v1"):\n'
        '        return {"id": paper_id, "title": "Synthetic rainfall"}\n'
        '    if paper_id == "9999.00002v1":\n'
        '        return {"id": "9999.00003v1", "title": "Different result"}\n'
        'ArxivFetcher.fetch_paper_by_id = by_id\n'
    )

    def api(path, method="GET"):
        with urlopen(Request(address + path, method=method), timeout=5) as response:
            return json.load(response)

    modern, legacy = "9999.00001v1", "math/9900001v1"
    with installed_server(tmp_path, fixture) as address:
        # Older versions could create a bookmark without its paper. A retry repairs it.
        with sqlite3.connect(tmp_path / "arxivscribe.db") as con:
            con.execute("INSERT INTO bookmarks (paper_id) VALUES (?)", (modern,))
        assert api("/api/collections")["collections"] == []
        assert api("/api/bookmark/" + modern, "POST")["status"] == "exists"
        legacy_url = "/api/bookmark/" + quote(legacy, safe="")
        assert api(legacy_url, "POST")["status"] == "ok"
        for missing in ("9999.00002v1", "9999.00004v1"):
            with pytest.raises(HTTPError) as error:
                api("/api/bookmark/" + missing, "POST")
            assert error.value.code == 502
        assert api("/api/collections")["collections"] == [{"name": "Reading List", "count": 2}]

    # Stored papers and repeat saves must remain usable after restart, with no remote lookup.
    (fixture / "sitecustomize.py").write_text(
        'from arxivscribe.arxiv.fetcher import ArxivFetcher\n'
        'async def offline(*args): raise AssertionError("unexpected network lookup")\n'
        'ArxivFetcher.fetch_paper_by_id = offline\n'
    )
    with installed_server(tmp_path, fixture) as address:
        saved = api("/api/export?fmt=json&collection=Reading%20List")
        assert {row["arxiv_id"] for row in saved} == {modern, legacy}
        assert all(row["title"] == "Synthetic rainfall" for row in saved)
        assert api(legacy_url, "POST")["status"] == "exists"
        assert api(legacy_url, "DELETE")["status"] == "ok"
        assert [row["id"] for row in api("/api/bookmarks")["bookmarks"]] == [modern]


@pytest.mark.skipif(os.getenv("ARXIVSCRIBE_BROWSER_TEST") != "1", reason="opt-in Chrome test")
def test_initial_paper_actions(tmp_path):
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import Select, WebDriverWait

    with installed_server(tmp_path) as address:
        with sqlite3.connect(tmp_path / "arxivscribe.db") as con:
            con.execute("INSERT INTO papers (id, title) VALUES (?, ?)", ("9999.00001v1", "Synthetic rainfall"))
        options = webdriver.ChromeOptions()
        options.add_argument("--headless=new")
        with webdriver.Chrome(options=options) as browser:
            browser.get(address)
            wait = WebDriverWait(browser, 10)
            card = browser.find_element(By.CSS_SELECTOR, "#papers .paper-card")
            card.find_element(By.CLASS_NAME, "vote-up").click()
            wait.until(lambda _: card.find_element(By.CLASS_NAME, "vote-score").text == "1")
            card.find_element(By.CLASS_NAME, "bookmark-btn").click()
            wait.until(lambda _: "Saved" in card.find_element(By.CLASS_NAME, "bookmark-btn").text)
            card.find_element(By.CLASS_NAME, "similar-btn").click()
            wait.until(EC.visibility_of_element_located((By.ID, "similar-modal")))
            browser.find_element(By.ID, "modal-close").click()

            Select(browser.find_element(By.ID, "sort-select")).select_by_value("title")
            wait.until(EC.staleness_of(card))
            browser.find_element(By.CSS_SELECTOR, "#papers .vote-up").click()
            wait.until(lambda b: b.find_element(By.CSS_SELECTOR, "#papers .vote-score").text == "2")
            browser.find_element(By.CSS_SELECTOR, ".tab[data-tab='bookmarks']").click()
            wait.until(EC.text_to_be_present_in_element((By.ID, "bookmarks-list"), "Synthetic rainfall"))


def test_collection_export_filters_before_limiting(tmp_path):
    with installed_server(tmp_path) as address:
        with sqlite3.connect(tmp_path / "arxivscribe.db") as con:
            records = [
                ("a", "Cobalt spectra", "", "", "Shelf"),
                ("b", "Mineral survey", "", "cobalt", "Shelf"),
                ("c", "Soil survey", "Cobalt in soil", "", "Shelf"),
                ("d", "Quartz", "", "", "Shelf"),
                ("e", "Cobalt outside shelf", "", "", "Other"),
            ]
            records.extend((f"f{i}", "Quartz", "", "", "Shelf") for i in range(100))
            for index, (pid, title, abstract, keywords, collection) in enumerate(records):
                con.execute("INSERT INTO papers (id, title, abstract, matched_keywords) VALUES (?, ?, ?, ?)",
                            (pid, title, abstract, keywords))
                con.execute("INSERT INTO bookmarks (paper_id, collection, created_at) VALUES (?, ?, ?)",
                            (pid, collection, f"2026-01-01T00:{index // 60:02d}:{index % 60:02d}"))
            con.execute("INSERT INTO bookmarks (paper_id, collection, created_at) VALUES (?, ?, ?)",
                        ("a", "Other", "2026-01-02T00:00:00"))

        def ids(params):
            with urlopen(address + "/api/export?fmt=json&" + params, timeout=5) as response:
                return [paper["arxiv_id"] for paper in json.load(response)]

        with sqlite3.connect(tmp_path / "arxivscribe.db") as con:
            for paper_id in ("2601.00001", "2601.00002"):
                con.execute("INSERT INTO papers (id, title) VALUES (?, ?)", (paper_id, "Same title"))
                con.execute("INSERT INTO bookmarks (paper_id, collection) VALUES (?, ?)",
                            (paper_id, "Étude & notes"))
        with urlopen(address + "/api/export?fmt=bibtex&collection=" + quote("Étude & notes"),
                     timeout=5) as response:
            header = response.headers["Content-Disposition"]
            assert header.endswith("filename*=UTF-8''%C3%89tude-notes.bib")
            bib = response.read().decode()
        with sqlite3.connect(tmp_path / "arxivscribe.db") as con:
            con.execute("INSERT INTO bookmarks (paper_id, collection) VALUES (?, ?)",
                        ("2601.00002", "E\u0301tude & notes"))
        with urlopen(address + "/api/export?fmt=bibtex&collection=" + quote("E\u0301tude & notes"),
                     timeout=5) as response:
            assert response.headers["Content-Disposition"] == header
            assert "@article{arxiv_2601_00002_undated," in response.read().decode()
        assert "@article{arxiv_2601_00001_undated," in bib
        assert "@article{arxiv_2601_00002_undated," in bib
        for query, filename in (("bookmarks=true", "reading-list.bib"), ("", "papers.bib")):
            with urlopen(address + "/api/export?fmt=bibtex&" + query, timeout=5) as response:
                assert response.headers["Content-Disposition"] == f'attachment; filename="{filename}"'
        for fmt, extension in (("markdown", "md"), ("csv", "csv"), ("json", "json")):
            endpoint = address + f"/api/export?fmt={fmt}&"
            with urlopen(endpoint + "collection=" + quote("Étude & notes"), timeout=5) as response:
                assert response.headers["Content-Disposition"] == (
                    f'attachment; filename="papers.{extension}"; filename*=UTF-8'
                    f"''%C3%89tude-notes.{extension}"
                )
            with urlopen(endpoint + "bookmarks=true", timeout=5) as response:
                assert response.headers["Content-Disposition"] == f'attachment; filename="reading-list.{extension}"'
        with sqlite3.connect(tmp_path / "arxivscribe.db") as con:
            con.execute("INSERT INTO bookmarks (paper_id, collection) VALUES (?, ?)",
                        ("2601.00001", "CON"))
        with urlopen(address + "/api/export?fmt=bibtex&collection=CON", timeout=5) as response:
            assert response.headers["Content-Disposition"] == 'attachment; filename="collection-CON.bib"'
            assert "@article{arxiv_2601_00001_undated," in response.read().decode()
        assert bib.count("title = {Same title}") == 2
        assert "abstract = {}" in bib
        assert "{None}" not in bib

        assert ids("collection=Shelf&keyword=cobalt&limit=2") == ["c", "b"]
        assert len(ids("collection=Shelf&limit=1")) == 1
        assert len(ids("collection=Shelf")) == 104
        assert ids("bookmarks=true&keyword=cobalt&limit=2") == ["a", "e"]
        assert ids("bookmarks=true&collection=Other&keyword=cobalt") == ["a", "e"]
        assert len(ids("bookmarks=true")) == 107
        assert len(ids("")) == 100
        with pytest.raises(HTTPError) as exc:
            ids("collection=Shelf&keyword=absent")
        assert exc.value.code == 404
