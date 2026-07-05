# zotero-download-md

Pipeline for working with scientific articles from Zotero: PDF extraction, conversion to Markdown, splitting into logical parts for use in article writing.

## Pipeline

```
Zotero → PDF → Markdown → logical parts (.md) → (use in article writing)
```

1. **PDF extraction** — downloading attachments from a Zotero library via the API.
2. **Conversion to Markdown** — converting PDF to `.md`.
3. **Splitting into parts** — LLM analyzes the document and splits it into logical sections, each into a separate `.md` file.

## Installation

Requires Python ≥ 3.14, package manager [uv](https://docs.astral.sh/uv/).

```bash
git clone <repo-url>
cd zotero-download-md
uv sync
```

## Configuration

Copy `.env.example` to `.env` and fill in the values.

Environment variables (via `.env` or shell export):

| Variable | Description |
|---|---|
| `ZOTERO_LOCAL_URL` | Local Zotero API URL (default: `http://127.0.0.1:23119`) |
| `ZOTERO_LIBRARY_ID` | Zotero library ID |
| `ZOTERO_LIBRARY_TYPE` | Library type: `user` or `group` (default: `user`) |
| `ZOTERO_LOCALE` | Locale for API responses (default: `en-US`) |
| `OPENAI_API_KEY` | OpenAI API key |
| `OPENAI_BASE_URL` | OpenAI API base URL |

## Running

```bash
uv run python main.py
```

## Development

```bash
make check     # lint + typecheck + test
make test      # tests with coverage
make lint      # ruff check
make format    # ruff format
make typecheck # ty check
make clean     # remove caches and artifacts
```

## Status

Project is in scaffold stage — structure is created, pipeline implementation is in progress.
