"""PDF conversion cache — metadata and skip logic."""

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pymupdf

if TYPE_CHECKING:
    from pathlib import Path


def is_cached(pdf_path: Path) -> bool:
    """Return True if .md and .meta.json exist and page_count matches total pages."""
    md_path = pdf_path.with_suffix(".md")
    meta_path = pdf_path.with_suffix(".meta.json")
    if not md_path.exists() or not meta_path.exists():
        return False
    try:
        doc = pymupdf.open(pdf_path)
        total_pages = len(doc)
        doc.close()
    except (pymupdf.FileDataError, pymupdf.FileNotFoundError, OSError):
        return False
    meta = read_cache_meta(pdf_path)
    if meta is None:
        return False
    return meta.get("page_count") == total_pages


def write_cache_meta(pdf_path: Path, page_count: int, skipped_pages: list[int] | None = None) -> None:
    """Write .meta.json with page_count, converted_at, skipped_pages."""
    meta_path = pdf_path.with_suffix(".meta.json")
    data = {
        "page_count": page_count,
        "converted_at": datetime.now(UTC).isoformat(),
        "skipped_pages": skipped_pages if skipped_pages is not None else [],
    }
    meta_path.write_text(json.dumps(data, indent=2))


def read_cache_meta(pdf_path: Path) -> dict | None:
    """Return parsed .meta.json dict or None if missing."""
    meta_path = pdf_path.with_suffix(".meta.json")
    if not meta_path.exists():
        return None
    try:
        return json.loads(meta_path.read_text())
    except json.JSONDecodeError:
        return None
