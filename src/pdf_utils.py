"""PDF splitting and rendering utilities using pymupdf."""


from typing import TYPE_CHECKING

import pymupdf
from loguru import logger

if TYPE_CHECKING:
    from pathlib import Path


def split_pdf_to_pages(pdf_path: Path, tmp_dir: Path) -> list[Path]:
    """Split a multi-page PDF into single-page PDFs in tmp_dir.

    Returns list of Paths to created files: page_001.pdf ... page_NNN.pdf.
    """
    try:
        doc = pymupdf.open(pdf_path)
    except Exception as e:
        msg = f"Failed to open PDF: {pdf_path}"
        logger.error(msg)
        raise RuntimeError(msg) from e

    paths: list[Path] = []
    num_pages = 0
    try:
        tmp_dir.mkdir(parents=True, exist_ok=True)
        for i, _page in enumerate(doc, start=1):
            with pymupdf.open() as single:
                single.insert_pdf(doc, from_page=i - 1, to_page=i - 1)
                out_path = tmp_dir / f"page_{i:03d}.pdf"
                single.save(out_path)
                paths.append(out_path)
        num_pages = len(doc)
    finally:
        doc.close()

    if not paths and num_pages > 0:
        msg = f"No pages extracted from: {pdf_path}"
        logger.error(msg)
        raise RuntimeError(msg)
    return paths


def render_page_to_png(page_pdf_path: Path, tmp_dir: Path, dpi: int = 150) -> Path:
    """Render the first page of a single-page PDF to PNG.

    Saves as {stem}.png in tmp_dir; returns Path to the PNG.
    """
    if dpi <= 0:
        msg = f"DPI must be positive, got {dpi}"
        raise ValueError(msg)

    try:
        doc = pymupdf.open(page_pdf_path)
    except Exception as e:
        msg = f"Failed to open page PDF: {page_pdf_path}"
        logger.error(msg)
        raise RuntimeError(msg) from e

    try:
        if len(doc) == 0:
            msg = f"PDF has no pages: {page_pdf_path}"
            logger.error(msg)
            raise RuntimeError(msg)
        page = doc[0]
        pix = page.get_pixmap(dpi=dpi)
        out_path = tmp_dir / f"{page_pdf_path.stem}.png"
        pix.save(out_path)
    finally:
        doc.close()

    return out_path
