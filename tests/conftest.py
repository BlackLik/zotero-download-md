import pytest

from src.config import get_settings


@pytest.fixture
def app_env(tmp_path, monkeypatch):
    """Override settings to use tmp_path with required Zotero fields."""
    get_settings.cache_clear()
    monkeypatch.setenv("COLLECTION_PATH", str(tmp_path))
    monkeypatch.setenv("ZOTERO_LOCAL_URL", "http://127.0.0.1:23119")
    monkeypatch.setenv("ZOTERO_LIBRARY_ID", "")
    yield tmp_path
    get_settings.cache_clear()
