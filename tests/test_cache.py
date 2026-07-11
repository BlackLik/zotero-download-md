"""Tests for cache — is_cached, write_cache_meta, read_cache_meta."""

import json

import pymupdf

from src.cache import is_cached, read_cache_meta, write_cache_meta


def _make_pdf(path, pages=1):
    """Helper: write a valid N-page PDF to `path` using pymupdf."""
    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page(width=300, height=300)
        page.insert_text((50, 150), "test page", fontsize=12)
    doc.save(path)
    doc.close()


class TestIsCached:
    def test_true_when_both_exist_and_match(self, tmp_path):
        pdf = tmp_path / "doc.pdf"
        _make_pdf(pdf, pages=5)
        pdf.with_suffix(".md").write_text("content")
        write_cache_meta(pdf, 5)
        assert is_cached(pdf) is True

    def test_false_md_missing(self, tmp_path):
        pdf = tmp_path / "doc.pdf"
        _make_pdf(pdf, pages=5)
        write_cache_meta(pdf, 5)
        assert is_cached(pdf) is False

    def test_false_meta_missing(self, tmp_path):
        pdf = tmp_path / "doc.pdf"
        _make_pdf(pdf, pages=5)
        pdf.with_suffix(".md").write_text("content")
        assert is_cached(pdf) is False

    def test_false_page_count_mismatch(self, tmp_path):
        pdf = tmp_path / "doc.pdf"
        _make_pdf(pdf, pages=5)
        pdf.with_suffix(".md").write_text("content")
        write_cache_meta(pdf, 3)
        assert is_cached(pdf) is False

    def test_corrupt_meta_json_not_cached(self, tmp_path):
        pdf = tmp_path / "doc.pdf"
        _make_pdf(pdf, pages=1)
        pdf.with_suffix(".md").write_text("content")
        pdf.with_suffix(".meta.json").write_text("not json")
        assert is_cached(pdf) is False

    def test_pdf_missing_not_cached(self, tmp_path):
        pdf = tmp_path / "doc.pdf"
        _make_pdf(pdf, pages=3)
        pdf.with_suffix(".md").write_text("content")
        write_cache_meta(pdf, 3)
        pdf.unlink()
        assert is_cached(pdf) is False


class TestWriteCacheMeta:
    def test_creates_valid_json(self, tmp_path):
        pdf = tmp_path / "doc.pdf"
        _make_pdf(pdf, pages=3)
        write_cache_meta(pdf, 3)
        meta_path = pdf.with_suffix(".meta.json")
        assert meta_path.exists()
        data = json.loads(meta_path.read_text())
        assert data["page_count"] == 3
        assert "converted_at" in data
        assert data["skipped_pages"] == []

    def test_overwrites_existing_meta(self, tmp_path):
        pdf = tmp_path / "doc.pdf"
        _make_pdf(pdf, pages=5)
        write_cache_meta(pdf, 2)
        write_cache_meta(pdf, 5)
        data = read_cache_meta(pdf)
        assert data
        assert data["page_count"] == 5


class TestResumeScenario:
    def test_partial_cache_not_fully_cached(self, tmp_path):
        pdf = tmp_path / "doc.pdf"
        _make_pdf(pdf, pages=10)
        pdf.with_suffix(".md").write_text("partial")
        write_cache_meta(pdf, 5)
        assert is_cached(pdf) is False
        data = read_cache_meta(pdf)
        assert data
        assert data["page_count"] == 5


class TestReadCacheMeta:
    def test_none_for_missing_file(self, tmp_path):
        assert read_cache_meta(tmp_path / "nonexistent.pdf") is None
