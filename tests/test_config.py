from pathlib import Path

from src.config import Settings


def test_default_collection_path():
    s = Settings()
    assert s.collection_path == Path("./data")


def test_collection_path_from_env(monkeypatch):
    monkeypatch.setenv("COLLECTION_PATH", "/custom/path")
    s = Settings()
    assert s.collection_path == Path("/custom/path")


def test_default_zotero_fields():
    s = Settings()
    assert s.zotero_library_id is None
    assert s.zotero_api_key is None


def test_default_openai_fields():
    s = Settings()
    assert s.openai_api_key is None
    assert s.openai_base_url is None


def test_zotero_fields_from_env(monkeypatch):
    monkeypatch.setenv("ZOTERO_LIBRARY_ID", "12345")
    monkeypatch.setenv("ZOTERO_API_KEY", "test_key")
    s = Settings()
    assert s.zotero_library_id == "12345"
    assert s.zotero_api_key == "test_key"


def test_openai_fields_from_env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.example.com")
    s = Settings()
    assert s.openai_api_key == "sk-test"
    assert s.openai_base_url == "https://api.example.com"


def test_empty_env_value_becomes_none(monkeypatch):
    monkeypatch.setenv("ZOTERO_API_KEY", "")
    s = Settings()
    assert s.zotero_api_key is None
