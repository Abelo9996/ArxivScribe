"""Print a BibTeX entry by exporting a temporary synthetic collection."""
import asyncio
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from arxivscribe.storage.db import DatabaseManager


async def seed(directory):
    db = DatabaseManager(str(directory / "arxivscribe.db"))
    await db.initialize()
    try:
        for key, title, collection in [
            ("sample-quartz", "Counting Quartz Grains", "Field notes"),
            ("sample-slate", "Sorting Slate", "Other papers"),
        ]:
            await db.store_paper_local({
                "id": key, "title": title, "authors": ["River and Stone Group"],
                "published": "2026-01-15", "abstract": "Synthetic citation example.",
            })
            await db.add_bookmark(key, collection)
    finally:
        await db.close()


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        asyncio.run(seed(directory))
        subprocess.run(
            [sys.executable, "-m", "arxivscribe.cli", "export",
             "--collection", "Field notes", "--format", "bibtex"],
            cwd=directory, check=True,
        )
