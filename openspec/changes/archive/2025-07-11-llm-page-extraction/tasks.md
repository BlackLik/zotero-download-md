## 1. Dependencies and Configuration

- [x] 1.1 Add `pymupdf` to `pyproject.toml` dependencies
- [x] 1.2 Add `LLM_MODEL` config field to `src/config.py` (default: auto-detect from API, with reasonable fallback like `"qwen2-vl"` or empty for auto)
- [x] 1.3 Add `LLM_PAGE_DPI` config field to `src/config.py` (default: `150`)
- [x] 1.4 Run `uv sync` to install new dependency

## 2. PDF Splitting Module

- [x] 2.1 Create `src/pdf_utils.py` with `split_pdf_to_pages(pdf_path, tmp_dir) -> list[Path]` — splits PDF into single-page PDFs using `pymupdf`, returns list of page file paths
- [x] 2.2 Add `render_page_to_png(page_pdf_path, tmp_dir, dpi) -> Path` to `src/pdf_utils.py` — renders single-page PDF to PNG at given DPI
- [x] 2.3 Write unit tests for `split_pdf_to_pages` and `render_page_to_png` in `tests/`

## 3. LLM Prompt

- [x] 3.1 Create `src/prompts/` directory
- [x] 3.2 Draft and review the prompt content: structure preservation, tables as `| col | col |` Markdown tables, formulas as LaTeX `$inline$` / `$$block$$`, charts/diagrams as ` ```puml ... ``` ` or text statistics, anti-hallucination guard ("DO NOT invent content"), header/footer skip
- [x] 3.3 Create `src/prompts/page_to_md.txt` with the drafted content — plain text prompt instructing LLM to extract Markdown (structure, tables as MD tables, formulas as LaTeX, charts/diagrams as PUML or text description, anti-hallucination guard, header/footer handling)
- [x] 3.4 Create `src/prompts/__init__.py` with `load_prompt() -> str` — reads `page_to_md.txt` and returns content as string (no parameters, no template rendering)

## 4. LLM Conversion Module

- [x] 4.1 Create `src/llm_convert.py` with `convert_page_to_md(image_path: Path, client: openai.AsyncOpenAI, model: str, prompt: str) -> str` — sends PNG to OpenAI Chat Completions API as `image_url` content block, returns Markdown string
- [x] 4.2 Add `tenacity` retry wrapper (3 retries, exponential backoff) to `convert_page_to_md`
- [x] 4.3 Write unit tests for `convert_page_to_md` (mock OpenAI client)

## 5. Cache Module (Incremental)

- [x] 5.1 Create `src/cache.py` with `is_cached(pdf_path: Path) -> bool` — derives `<pdf_name>.md` and `<pdf_name>.meta.json` paths internally, checks `.md` and `.meta.json` existence + full page count match. If `page_count` in meta equals total PDF pages → cache hit
- [x] 5.2 Add `write_cache_meta(pdf_path: Path, page_count: int) -> None` — writes/updates `<pdf_name>.meta.json` with `page_count` and `converted_at` (ISO 8601). Called after EACH successful page conversion, not just at the end
- [x] 5.3 Write unit tests for cache functions (including resume-after-interruption scenario)

## 6. Graph Integration

- [x] 6.1 Add fields to `PdfDownloadState` in `src/graph.py`: `cache_hit: bool = False`, `temp_dir: str | None = None`, `total_pages: int = 0`
- [x] 6.2 Create `make_split_pdf_node()` in `src/graph.py` — splits PDF into single-page files in temp dir, checks cache via `is_cached()`, returns state with `cache_hit` flag and page list
- [x] 6.3 Create `make_convert_pages_node()` in `src/graph.py` — loops over pages: render PNG → LLM convert → append to `<pdf_name>.md` with `<!-- page N -->` separator → update `.meta.json` incrementally → delete page PDF on success. After all pages processed, delete the temporary directory. Skips already-written pages (resume from `page_count + 1`)
- [x] 6.4 Add page separator format: `<!-- page N -->` between pages (not `---`, to avoid YAML frontmatter conflict)
- [x] 6.5 Update graph structure: `download_pdf → split_pdf` → conditional edge (cache hit → END, else → `convert_pages` → END). Remove old `convert_to_markdown` node
- [x] 6.6 Update `src/app.py` if needed (new node names in graph invocation)
- [x] 6.7 Write integration test for the full pipeline (mock LLM client)

## 7. Cleanup

- [x] 7.1 Remove unused `markitdown` import/code from `src/graph.py`
- [x] 7.2 Remove `markitdown[all]` from dependencies in `pyproject.toml` (no fallback by design)
- [x] 7.3 Run `make check` (lint + typecheck + test) and fix any issues
- [x] 7.4 Update `src/AGENTS.md` if module structure or contracts changed
