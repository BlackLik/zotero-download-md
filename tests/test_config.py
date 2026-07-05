from pathlib import Path

from src.config import Settings


def test_default_collection_path():
    s = Settings()
    assert Path("./data") == s.COLLECTION_PATH


def test_collection_path_from_env(monkeypatch):
    monkeypatch.setenv("COLLECTION_PATH", "/custom/path")
    s = Settings()
    assert Path("/custom/path") == s.COLLECTION_PATH


def test_default_zotero_fields():
    s = Settings()
    assert s.ZOTERO_LOCAL_URL == "http://127.0.0.1:23119"
    assert s.ZOTERO_LIBRARY_ID == ""
    assert s.ZOTERO_LIBRARY_TYPE == "user"


def test_default_openai_fields():
    s = Settings()
    assert s.OPENAI_API_KEY is None
    assert s.OPENAI_BASE_URL is None


def test_zotero_fields_from_env(monkeypatch):
    monkeypatch.setenv("ZOTERO_LOCAL_URL", "http://localhost:23119")
    monkeypatch.setenv("ZOTERO_LIBRARY_ID", "12345")
    monkeypatch.setenv("ZOTERO_LIBRARY_TYPE", "group")
    s = Settings()
    assert s.ZOTERO_LOCAL_URL == "http://localhost:23119"
    assert s.ZOTERO_LIBRARY_ID == "12345"
    assert s.ZOTERO_LIBRARY_TYPE == "group"


def test_openai_fields_from_env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.example.com")
    s = Settings()
    assert s.OPENAI_API_KEY == "sk-test"
    assert s.OPENAI_BASE_URL == "https://api.example.com"


def test_empty_env_value_becomes_none(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    s = Settings()
    assert s.OPENAI_API_KEY is None
