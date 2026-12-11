"""A citation can report only the publication year present in its metadata."""
import pytest

from arxivscribe.export import export_bibtex, export_markdown


@pytest.mark.parametrize("published", ["", None, "unavailable"])
def test_bibtex_omits_an_unknown_year(published):
    entry = export_bibtex([{"id": "1234.00001", "title": "Synthetic", "published": published}])
    assert entry.startswith("@article{arxiv_1234_00001_undated,")
    assert "year =" not in entry


def test_bibtex_keeps_a_recorded_publication_year():
    entry = export_bibtex([{"id": "1234.00002", "published": "2024-09-01T00:00:00Z"}])
    assert entry.startswith("@article{arxiv_1234_00002_2024,")
    assert "year = {2024}," in entry


def test_bibtex_preserves_long_abstract_with_literal_braces():
    abstract = "a" * 499 + "{cobalt} sample"
    entries = export_bibtex([
        {"id": "1", "abstract": abstract},
        {"id": "2", "abstract": "Second paper"},
    ])
    assert "a" * 499 + r"\{cobalt\} sample" in entries
    assert "@article{arxiv_2_undated," in entries


def test_bibtex_preserves_a_literal_and_in_one_author():
    entry = export_bibtex([{"authors": ["Research and Data Group", "A One", "Brandon Sand"]}])
    assert "author = {{Research and Data Group} and A One and Brandon Sand}" in entry


def test_markdown_title_preserves_unpaired_brackets_and_wrapped_titles():
    paper = {'title': 'Notes on [O III\n and page 3]', 'url': 'https://arxiv.org/abs/1706.03762'}
    assert r'## 1. [Notes on \[O III and page 3\]](https://arxiv.org/abs/1706.03762)' in export_markdown([paper])
