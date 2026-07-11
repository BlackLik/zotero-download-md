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
| `LLM_MODEL` | `str` | `""` |
| `LLM_PAGE_DPI` | `int` | `150` |

### Graph pipeline — `src/graph.py`

- Graph: `START → download_pdf → split_pdf → conditional(cache_hit? END : convert_pages) → END`
- `make_download_node(client)` — copies PDF from Zotero source to collection path
- `make_split_pdf_node()` — splits PDF into single-page PDFs in temp dir, checks cache
- `make_convert_pages_node()` — async: renders each page to PNG, sends to LLM (OpenAI-compatible), appends to `.md` file
- Cache: incremental — pages already converted are skipped via `src/cache.py` metadata
- Download error → state is cascaded through pipeline with `md_status="error"`

## Work Guidance

- LangGraph pipeline: download → split → LLM convert. Async graph execution via `graph.ainvoke()` in `app.py`.

## Verification

## Child DOX Index

None.
