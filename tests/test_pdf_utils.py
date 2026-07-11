"""Tests for pdf_utils — split and render."""

import pymupdf
import pytest

from src.pdf_utils import render_page_to_png, split_pdf_to_pages


def _make_pdf(path, pages=1):
    """Helper: write a valid N-page PDF to `path` using pymupdf."""
    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page(width=300, height=300)
        page.insert_text((50, 150), "test page", fontsize=12)
    doc.save(path)
    doc.close()


def test_split_multi_page(tmp_path):
    """3-page PDF → 3 single-page PDFs, named page_001..page_003."""
    pdf = tmp_path / "input.pdf"
    _make_pdf(pdf, pages=3)

    result = split_pdf_to_pages(pdf, tmp_path / "pages")
    assert len(result) == 3
    for i, p in enumerate(result, start=1):
        assert p.name == f"page_{i:03d}.pdf"
        assert p.exists()
        assert p.stat().st_size > 0


def test_split_single_page(tmp_path):
    """1-page PDF → exactly 1 single-page PDF."""
    pdf = tmp_path / "single.pdf"
    _make_pdf(pdf, pages=1)

    result = split_pdf_to_pages(pdf, tmp_path / "pages")
    assert len(result) == 1
    assert result[0].name == "page_001.pdf"
    assert result[0].exists()


def test_split_zero_page_pdf(tmp_path):
    """0-page PDF → empty list, no crash."""
    pdf = tmp_path / "zero.pdf"
    pdf.write_bytes(
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\n"
        b"xref\n"
        b"0 3\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000062 00000 n \n"
        b"trailer\n<< /Size 3 /Root 1 0 R >>\n"
        b"startxref\n116\n%%EOF\n"
    )
    result = split_pdf_to_pages(pdf, tmp_path / "pages")
    assert result == []


def test_split_corrupt_file(tmp_path):
    """Non-PDF input → RuntimeError."""
    bad = tmp_path / "bad.pdf"
    bad.write_text("not a pdf")
    with pytest.raises(RuntimeError, match="Failed to open PDF"):
        split_pdf_to_pages(bad, tmp_path)


def test_render_creates_png(tmp_path):
    """Single-page PDF renders to a non-empty PNG."""
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    pdf = tmp_path / "input.pdf"
    _make_pdf(pdf, pages=1)

    page_pdfs = split_pdf_to_pages(pdf, pages_dir)
    png = render_page_to_png(page_pdfs[0], pages_dir)

    assert png.suffix == ".png"
    assert png.exists()
    assert png.stat().st_size > 0


def test_render_corrupt_page(tmp_path):
    """Corrupt single-page PDF → RuntimeError on render."""
    bad = tmp_path / "bad_page.pdf"
    bad.write_text("garbage")
    with pytest.raises(RuntimeError, match="Failed to open page PDF"):
        render_page_to_png(bad, tmp_path)


@pytest.mark.parametrize("dpi", [-1, 0])
def test_render_invalid_dpi(tmp_path, dpi):
    """Negative or zero DPI → ValueError."""
    pdf = tmp_path / "input.pdf"
    _make_pdf(pdf, pages=1)
    with pytest.raises(ValueError, match="DPI must be positive"):
        render_page_to_png(pdf, tmp_path, dpi=dpi)


def test_render_empty_page_pdf(tmp_path):
    """0-page PDF → RuntimeError."""
    pdf = tmp_path / "zero.pdf"
    pdf.write_bytes(
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\n"
        b"xref\n"
        b"0 3\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000062 00000 n \n"
        b"trailer\n<< /Size 3 /Root 1 0 R >>\n"
        b"startxref\n116\n%%EOF\n"
    )
    with pytest.raises(RuntimeError):
        render_page_to_png(pdf, tmp_path)
