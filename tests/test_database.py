"""Unit tests for database operations."""
import sqlite3

import pytest
from arxivscribe.storage.db import DatabaseManager


@pytest.fixture
async def db(tmp_path):
    """Create test database."""
    db_path = tmp_path / "papers.db"
    db = DatabaseManager(db_path)
    await db.initialize()
    yield db
    await db.close()


@pytest.mark.asyncio
async def test_add_subscription(db):
    result = await db.add_subscription(123, 456, "attention")
    assert result is True
    # Duplicate
    result = await db.add_subscription(123, 456, "attention")
    assert result is False


@pytest.mark.asyncio
async def test_get_subscriptions(db):
    await db.add_subscription(123, 456, "attention")
    await db.add_subscription(123, 456, "transformer")
    keywords = await db.get_channel_subscriptions(123, 456)
    assert len(keywords) == 2
    assert "attention" in keywords
    assert "transformer" in keywords


@pytest.mark.asyncio
async def test_remove_subscription(db):
    await db.add_subscription(123, 456, "attention")
    result = await db.remove_subscription(123, 456, "attention")
    assert result is True
    keywords = await db.get_channel_subscriptions(123, 456)
    assert len(keywords) == 0


@pytest.mark.asyncio
async def test_store_and_check_paper(db):
    paper = {
        'id': '2301.00001', 'title': 'Test Paper',
        'abstract': 'Test abstract', 'authors': ['John Doe'],
        'published': '2023-01-01', 'categories': ['cs.LG'],
        'url': 'http://arxiv.org/abs/2301.00001',
        'pdf_url': 'http://arxiv.org/pdf/2301.00001',
        'summary': 'Test summary'
    }
    await db.store_paper_local(paper)
    assert await db.is_paper_stored('2301.00001') is True
    assert await db.is_paper_stored('2301.00002') is False


@pytest.mark.asyncio
async def test_votes(db):
    paper = {
        'id': '2301.00001', 'title': 'Test Paper',
        'authors': [], 'url': 'http://test.com'
    }
    await db.store_paper_local(paper)
    await db.vote_paper(paper['id'], 1)
    await db.vote_paper(paper['id'], 1)
    assert await db.get_paper_score(paper['id']) == 2
    await db.vote_paper(paper['id'], -1)
    assert await db.get_paper_score(paper['id']) == 1


@pytest.mark.asyncio
async def test_stats(db):
    await db.add_subscription(123, 456, "attention")
    paper = {
        'id': '2301.00001', 'title': 'Test',
        'authors': [], 'url': 'http://test.com'
    }
    await db.store_paper_local(paper)
    stats = await db.get_global_stats()
    assert stats['total_subscriptions'] == 1
    assert stats['total_papers'] == 1

@pytest.mark.asyncio
async def test_author_lists_on_an_existing_database(tmp_path):
    path = tmp_path / "papers.db"
    with sqlite3.connect(path) as old:
        old.execute("""CREATE TABLE papers (id TEXT PRIMARY KEY, title TEXT NOT NULL,
            abstract TEXT, authors TEXT, published TEXT, categories TEXT, primary_category TEXT,
            url TEXT, pdf_url TEXT, summary TEXT, matched_keywords TEXT, score INTEGER DEFAULT 0,
            fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        old.execute("INSERT INTO papers (id, title, authors) VALUES (?, ?, ?)",
                    ("old", "Old paper", "A. Green,B. Brown"))
    db = DatabaseManager(path)
    try:
        await db.initialize()
        await db.initialize()
        assert (await db.get_paper_by_id("old"))["authors"] == ["A. Green", "B. Brown"]
        names = ["Atlas, Jr.", 'Blue "B" Chen']
        await db.store_paper_local({"id": "new", "title": "New paper", "authors": names})
        await db.add_bookmark("new", "Shelf")
        paper, = await db.get_bookmarks("Shelf")
        assert paper["authors"] == names
        assert paper["collection"] == "Shelf"
    finally:
        await db.close()
