from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_ignore_empty": True}

    collection_path: Path = Path("./data")
    zotero_library_id: str | None = None
    zotero_api_key: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str | None = None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
