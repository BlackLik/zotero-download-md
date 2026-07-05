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
| `collection_path` | `Path` | `./data` |
| `zotero_library_id` | `str \| None` | `None` |
| `zotero_api_key` | `str \| None` | `None` |
| `openai_api_key` | `str \| None` | `None` |
| `openai_base_url` | `str \| None` | `None` |

## Work Guidance

## Verification

## Child DOX Index

None.
