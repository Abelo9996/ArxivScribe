"""Exercise the web entry point with an empty working directory and no credentials."""
import os
import shutil
import subprocess
import sys
import time
from urllib.request import urlopen


def test_installed_web_app(tmp_path):
    cli = shutil.which("arxivscribe", path=os.path.dirname(sys.executable))
    assert cli, "Install the project before running the tests"
    env = {k: v for k, v in os.environ.items()
           if k not in {"OPENAI_API_KEY", "HUGGINGFACE_API_KEY", "SMTP_USER", "SMTP_PASS", "PYTHONPATH"}}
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
        with urlopen(address, timeout=5) as response:
            page = response.read().decode()
        assert "<title>ArxivScribe</title>" in page
        assert "attention" in page
        for path in ("/static/css/style.css", "/static/js/app.js"):
            with urlopen(address + path, timeout=5) as response:
                assert response.status == 200 and response.read()
    finally:
        server.terminate()
        server.wait(timeout=10)
