import asyncio
import json

from click.testing import CliRunner

from arxivscribe.cli import cli
from arxivscribe.storage.db import DatabaseManager


def test_export_named_collection(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    async def seed():
        db = DatabaseManager()
        await db.initialize()
        for ident, collection in [("a", "Shelf"), ("b", "Other")]:
            await db.store_paper_local(dict(id=ident, title="Shared keyword",
                                            authors=["Example"], abstract="Synthetic"))
            await db.add_bookmark(ident, collection)
        await db.close()

    asyncio.run(seed())
    runner = CliRunner()
    result = runner.invoke(cli, ["export", "--collection", "Shelf", "--keyword", "Shared",
                                 "--format", "json", "--output", "shelf.json"])
    assert result.exit_code == 0, result.output
    assert [p["arxiv_id"] for p in json.loads((tmp_path / "shelf.json").read_text())] == ["a"]

    exported = tmp_path / "shelf.csv"
    result = runner.invoke(cli, ["export", "--collection", "Shelf", "--format", "csv", "-o", str(exported)])
    assert result.exit_code == 0, result.output
    rows = exported.read_bytes().split(b"\r\n")
    assert len(rows) == 3 and rows[-1] == b""
    assert rows[1].startswith(b"a,Shared keyword,")
    assert b"\r" not in b"".join(rows)
    assert b"\n" not in b"".join(rows)


def test_export_rejects_nonpositive_limit_before_writing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "citations.bib"
    output.write_text("existing export")
    for value in ("0", "-1"):
        result = CliRunner().invoke(cli, ["export", "--limit", value, "--output", str(output)])
        assert result.exit_code == 2
        assert "--limit" in result.output
        assert output.read_text() == "existing export"
