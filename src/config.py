from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import model_validator
from pydantic_settings import BaseSettings

_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_ignore_empty": True}

    COLLECTION_PATH: Path = Path("./data")
    ZOTERO_LOCAL_URL: str = "http://127.0.0.1:23119"
    ZOTERO_LIBRARY_ID: str = ""
    ZOTERO_LIBRARY_TYPE: Literal["user", "group"] = "user"
    ZOTERO_LOCALE: str = "en-US"
    OPENAI_API_KEY: str | None = None
    OPENAI_BASE_URL: str | None = None
    LLM_MODEL: str = ""
    LLM_PAGE_DPI: int = 150

    @model_validator(mode="after")
    def _validate_local_url(self) -> Settings:
        parsed = urlparse(self.ZOTERO_LOCAL_URL)
        host = (parsed.hostname or "").lower()
        if host not in _LOCAL_HOSTS:
            msg = f"ZOTERO_LOCAL_URL must point to localhost, got: {self.ZOTERO_LOCAL_URL}"
            raise ValueError(msg)
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
