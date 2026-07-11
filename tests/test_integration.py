"""Integration tests for the LLM page extraction pipeline (Group 6)."""

import json
import shutil
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pymupdf
import pytest

from src.graph import PdfDownloadState, make_convert_pages_node, make_split_pdf_node


@pytest.fixture
def multi_page_pdf(tmp_path):
    """Create a 4-page PDF and return its path."""
    pdf_path = tmp_path / "test.pdf"
    doc = pymupdf.open()
    for i in range(4):
        page = doc.new_page(width=595, height=842)
        page.insert_text((50, 72), f"Page {i + 1} content", fontsize=12)
    doc.save(pdf_path)
    doc.close()
    return pdf_path


def _make_mock_response(text: str):
    resp = MagicMock()
    resp.choices = [MagicMock()]
    resp.choices[0].message.content = text
    return resp


def test_split_pdf_node(multi_page_pdf):
    """split_pdf creates temp dir, splits pages, detects cache state."""
    state = PdfDownloadState(
        item_key="ABC123",
        filename="test.pdf",
        local_path=str(multi_page_pdf),
        status="downloaded",
    )
    node = make_split_pdf_node()
    result = node(state)

    assert result.status != "error"
    assert result.total_pages == 4
    assert len(result.page_files) == 4
    assert result.temp_dir is not None
    assert result.cache_hit is False

    temp_dir = result.temp_dir
    assert temp_dir is not None
    shutil.rmtree(temp_dir, ignore_errors=True)


def test_split_pdf_cache_hit(multi_page_pdf, app_env):
    """split_pdf detects cache hit when .md and .meta.json exist with correct page count."""
    pdf_path = multi_page_pdf
    md_path = pdf_path.with_suffix(".md")
    meta_path = pdf_path.with_suffix(".meta.json")

    md_path.write_text("# content")
    meta_path.write_text(json.dumps({"page_count": 4, "converted_at": "", "skipped_pages": []}))

    state = PdfDownloadState(
        item_key="ABC123",
        filename="test.pdf",
        local_path=str(pdf_path),
        status="downloaded",
    )
    node = make_split_pdf_node()
    result = node(state)

    assert result.cache_hit is True

    if result.temp_dir:
        shutil.rmtree(result.temp_dir, ignore_errors=True)


@pytest.mark.asyncio
async def test_full_pipeline(multi_page_pdf, app_env, monkeypatch):
    """End-to-end: split + convert with mocked LLM, verify .md, .meta.json, temp cleanup."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")

    pdf_path = multi_page_pdf
    state = PdfDownloadState(
        item_key="ABC123",
        filename="test.pdf",
        local_path=str(pdf_path),
        status="downloaded",
    )

    # Split
    split_node = make_split_pdf_node()
    state = split_node(state)
    assert state.status != "error"
    assert state.total_pages == 4

    # Mock AsyncOpenAI
    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock()
    call_count = 0

    async def fake_create(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return _make_mock_response(f"# Page {call_count}")

    mock_client.chat.completions.create.side_effect = fake_create

    with (
        patch("openai.AsyncOpenAI", return_value=mock_client),
        patch("src.graph.load_prompt", return_value="Extract markdown from this page."),
    ):
        convert_node = make_convert_pages_node()
        state = await convert_node(state)

    # Assert
    assert state.md_status == "converted"
    md_path = Path(state.markdown_path)
    assert md_path.exists()
    content = md_path.read_text()
    assert "<!-- page 1 -->" in content
    assert "<!-- page 2 -->" in content
    assert "<!-- page 3 -->" in content
    assert "<!-- page 4 -->" in content
    assert "# Page 1" in content

    # .meta.json
    meta_path = pdf_path.with_suffix(".meta.json")
    assert meta_path.exists()
    meta = json.loads(meta_path.read_text())
    assert meta["page_count"] == 4
    assert meta["skipped_pages"] == []

    # Temp dir cleaned up
    assert state.temp_dir is not None
    temp_path = Path(state.temp_dir)
    assert not temp_path.exists() or not any(temp_path.iterdir())

    assert call_count == 4


@pytest.mark.asyncio
async def test_resume_from_cache(multi_page_pdf, app_env, monkeypatch):
    """Already-converted pages are skipped on re-run."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")

    pdf_path = multi_page_pdf
    md_path = pdf_path.with_suffix(".md")
    meta_path = pdf_path.with_suffix(".meta.json")

    # Pre-populate cache: 2 of 4 pages done
    md_path.write_text("<!-- page 1 -->\n# Page 1\n<!-- page 2 -->\n# Page 2\n")
    meta_path.write_text(json.dumps({"page_count": 2, "converted_at": "", "skipped_pages": []}))

    state = PdfDownloadState(
        item_key="ABC123",
        filename="test.pdf",
        local_path=str(pdf_path),
        status="downloaded",
    )

    split_node = make_split_pdf_node()
    state = split_node(state)
    assert state.cache_hit is False  # Not fully cached
    assert state.total_pages == 4

    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock()
    call_count = 0

    async def fake_create(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return _make_mock_response(f"# Page {call_count + 2}")

    mock_client.chat.completions.create.side_effect = fake_create

    with (
        patch("openai.AsyncOpenAI", return_value=mock_client),
        patch("src.graph.load_prompt", return_value="Extract markdown."),
    ):
        convert_node = make_convert_pages_node()
        state = await convert_node(state)

    assert state.md_status == "converted"
    content = md_path.read_text()
    assert "<!-- page 3 -->" in content
    assert "<!-- page 4 -->" in content
    assert "# Page 3" in content
    assert call_count == 2  # Only pages 3 and 4 were converted

    if state.temp_dir:
        shutil.rmtree(state.temp_dir, ignore_errors=True)
