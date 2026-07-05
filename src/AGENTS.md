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

### Graph pipeline — `src/graph.py`

- Graph: `START → download_pdf → convert_to_markdown → END`
- `make_download_node(client)` — copies PDF from Zotero source to collection path
- `make_convert_node()` — converts PDF → Markdown via `markitdown.MarkItDown` (instantiated once in closure factory)
- Convert skip-if-exists: `.md` file with `st_size > 0` is not overwritten
- Empty conversion result (scanned PDF) → `md_status="error"`, no file written
- Download error propagates: convert node sets `md_status="error"` without invoking MarkItDown

## Work Guidance

- LangGraph pipeline: download PDF then convert to Markdown. Future nodes (LLM enrichment) will extend the graph.

## Verification

## Child DOX Index

None.
