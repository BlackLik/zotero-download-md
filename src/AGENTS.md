# src/

## Purpose

Application source. Entry point is `main.py` at repo root.

## Ownership

All production Python modules live here.

## Local Contracts

### Configuration — `src/config.py`

- `Settings(BaseSettings)` from pydantic-settings, loaded via `get_settings()` (cached)
- Sources: environment variables, `.env` file (auto-loaded by pydantic-settings)
- `env_ignore_empty: True` — empty env vars read as `None`

| Field | Type | Default |
|-------|------|---------|
| `COLLECTION_PATH` | `Path` | `./data` |
| `ZOTERO_LOCAL_URL` | `str` | `http://127.0.0.1:23119` |
| `ZOTERO_LIBRARY_ID` | `str` | `""` |
| `ZOTERO_LIBRARY_TYPE` | `Literal["user", "group"]` | `"user"` |
| `ZOTERO_LOCALE` | `str` | `"en-US"` |
| `OPENAI_API_KEY` | `str \| None` | `None` |
| `OPENAI_BASE_URL` | `str \| None` | `None` |

## Work Guidance

- LangGraph is used for the download pipeline to support future multi-step processing (PDF → Markdown conversion, LLM enrichment nodes)

## Verification

## Child DOX Index

None.
