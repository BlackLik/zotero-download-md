from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.app import run
from src.config import get_settings
from src.graph import PdfDownloadState, make_download_node


@pytest.fixture
def app_env(tmp_path, monkeypatch):
    """Override settings to use tmp_path with required Zotero fields."""
    get_settings.cache_clear()
    monkeypatch.setenv("COLLECTION_PATH", str(tmp_path))
    monkeypatch.setenv("ZOTERO_LOCAL_URL", "http://127.0.0.1:23119")
    monkeypatch.setenv("ZOTERO_LIBRARY_ID", "")
    yield tmp_path
    get_settings.cache_clear()


def _make_mock_pyzotero(source_file):
    """Create a configured mock pyzotero.Zotero."""
    mock_zot = MagicMock()

    pdf_items = [
        {
            "key": "ABC123",
            "data": {
                "key": "ABC123",
                "contentType": "application/pdf",
                "filename": "test.pdf",
                "parentItem": "PARENT1",
            },
            "links": {"enclosure": {"href": f"file://{source_file}"}},
        }
    ]
    parent_items = [
        {"key": "PARENT1", "data": {"key": "PARENT1", "collections": ["COLL1"]}}
    ]
    collections_resp = [
        {"key": "COLL1", "data": {"key": "COLL1", "name": "TestCollection", "parentCollection": False}}
    ]

    mock_zot.top.return_value = [{"key": "something"}]

    def items_side_effect(**kwargs):
        if kwargs.get("itemType") == "attachment":
            return pdf_items
        return parent_items

    mock_zot.items.side_effect = items_side_effect
    mock_zot.item.side_effect = lambda key: parent_items[0] if key == "PARENT1" else None
    mock_zot.collections.return_value = collections_resp
    mock_zot.everything.side_effect = lambda x: x if isinstance(x, list) else []

    return mock_zot


@pytest.fixture
def mock_pyzotero(tmp_path):
    """Mock pyzotero.Zotero for local Zotero API."""
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    source_file = source_dir / "test.pdf"
    source_file.write_text("fake-pdf")

    mock_zot = _make_mock_pyzotero(source_file)
    with patch("src.zotero_client.zotero.Zotero", return_value=mock_zot):
        yield mock_zot


def test_download_pdf_creates_file(mock_pyzotero, app_env):
    """PDF скопировался по правильному пути."""
    run()
    assert (app_env / "TestCollection" / "ABC123" / "test.pdf").exists()


def test_download_pdf_skips_existing(mock_pyzotero, app_env):
    """Если файл уже есть — skip."""
    target = app_env / "TestCollection" / "ABC123"
    target.mkdir(parents=True)
    (target / "test.pdf").write_text("original")

    run()
    assert (target / "test.pdf").read_text() == "original"


def test_collection_path_structure(mock_pyzotero, app_env):
    """Директория создана с правильной структурой ./<collection_path>/<item_key>/."""
    run()
    assert (app_env / "TestCollection" / "ABC123").is_dir()
    assert (app_env / "TestCollection" / "ABC123" / "test.pdf").is_file()


def test_path_traversal_blocked(tmp_path, monkeypatch):
    """Path traversal в filename блокируется."""
    get_settings.cache_clear()
    monkeypatch.setenv("COLLECTION_PATH", str(tmp_path))
    monkeypatch.setenv("ZOTERO_LIBRARY_ID", "")

    mock_client = MagicMock()
    node = make_download_node(mock_client)
    state = PdfDownloadState(
        item_key="ABC123",
        filename="../../evil.pdf",
        collection_path="",
        source_path=Path("/some/source.pdf"),
    )
    with pytest.raises(ValueError, match="Path traversal"):
        node(state)
    get_settings.cache_clear()


def test_collection_name_traversal_blocked(tmp_path, monkeypatch):
    """Path traversal в collection name блокируется."""
    get_settings.cache_clear()
    monkeypatch.setenv("COLLECTION_PATH", str(tmp_path))
    monkeypatch.setenv("ZOTERO_LIBRARY_ID", "")

    mock_client = MagicMock()
    node = make_download_node(mock_client)
    state = PdfDownloadState(
        item_key="ABC123",
        filename="test.pdf",
        collection_path="../../evil",
        source_path=Path("/some/source.pdf"),
    )
    with pytest.raises(ValueError, match="Path traversal"):
        node(state)
    get_settings.cache_clear()


def test_download_error_status(tmp_path):
    """Когда copy_pdf() падает — status='error'."""
    mock_client = MagicMock()
    mock_client._copy_pdf.side_effect = RuntimeError("network error")
    node = make_download_node(mock_client)
    source_file = tmp_path / "source" / "test.pdf"
    source_file.parent.mkdir()
    source_file.write_text("fake-pdf")
    state = PdfDownloadState(
        item_key="ABC123",
        filename="test.pdf",
        collection_path="TestCollection",
        source_path=source_file,
    )
    result = node(state)
    assert result.status == "error"
    assert result.error is not None
    assert "network error" in result.error


def test_filename_with_subdirectory_blocked(tmp_path, monkeypatch):
    """Filename с поддиректорией блокируется."""
    get_settings.cache_clear()
    monkeypatch.setenv("COLLECTION_PATH", str(tmp_path))
    monkeypatch.setenv("ZOTERO_LIBRARY_ID", "")

    mock_client = MagicMock()
    node = make_download_node(mock_client)
    state = PdfDownloadState(
        item_key="ABC123",
        filename="subdir/test.pdf",
        collection_path="TestCollection",
        source_path=Path("/some/source.pdf"),
    )
    with pytest.raises(ValueError, match="Path traversal"):
        node(state)
    get_settings.cache_clear()
