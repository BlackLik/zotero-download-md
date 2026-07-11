import shutil
import tempfile
from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Any, Literal

import httpx
import openai
import pymupdf
from langgraph.graph import END, START, StateGraph
from loguru import logger
from pydantic import BaseModel

from src.cache import is_cached, read_cache_meta, write_cache_meta
from src.config import get_settings
from src.llm_convert import convert_page_to_md
from src.pdf_utils import render_page_to_png, split_pdf_to_pages
from src.prompts import load_prompt

if TYPE_CHECKING:
    from collections.abc import Callable

    from langgraph.graph.state import CompiledStateGraph

    from src.zotero_client import ZoteroClient


class PdfDownloadState(BaseModel):
    item_key: str
    filename: str
    parent_key: str | None = None
    collection_path: str = ""
    source_path: Path | None = None
    local_path: str | None = None
    status: Literal["pending", "downloaded", "skipped", "error"] = "pending"
    error: str | None = None
    markdown_path: str | None = None
    md_status: Literal["converted", "skipped", "error"] | None = None
    md_error: str | None = None
    cache_hit: bool = False
    temp_dir: str | None = None
    total_pages: int = 0
    page_files: list[str] = []


def make_download_node(client: ZoteroClient) -> Callable[[PdfDownloadState], PdfDownloadState]:
    def download_pdf(state: PdfDownloadState) -> PdfDownloadState:
        settings = get_settings()
        base = settings.COLLECTION_PATH

        if state.collection_path:
            target_dir = (base / state.collection_path / state.item_key).resolve()
        else:
            target_dir = (base / state.item_key).resolve()
        if not target_dir.is_relative_to(base.resolve()):
            msg = f"Path traversal detected: {target_dir}"
            raise ValueError(msg)
        if PurePath(state.filename).name != state.filename:
            msg = f"Path traversal detected in filename: {state.filename}"
            raise ValueError(msg)
        target_file = target_dir / state.filename
        if not target_file.resolve().is_relative_to(target_dir.resolve()):
            msg = f"Path traversal detected in filename: {target_file}"
            raise ValueError(msg)

        if target_file.exists() and target_file.stat().st_size > 0:
            logger.warning("Skipping {} — already exists", target_file)
            return state.model_copy(update={"local_path": str(target_file), "status": "skipped"})

        if not state.source_path:
            return state.model_copy(update={"status": "error", "error": "Source path not available"})
        if not state.source_path.exists():
            return state.model_copy(update={"status": "error", "error": f"Source file not found: {state.source_path}"})

        try:
            logger.info("Copying {} → {}", state.item_key, target_dir)
            result_path = client._copy_pdf(state.source_path, target_dir, state.filename)  # noqa: SLF001
            return state.model_copy(update={"local_path": str(result_path), "status": "downloaded"})
        except Exception as e:
            logger.exception("Failed to copy {}", state.item_key)
            return state.model_copy(update={"status": "error", "error": str(e)})

    return download_pdf


def make_split_pdf_node() -> Callable[[PdfDownloadState], PdfDownloadState]:
    def split_pdf(state: PdfDownloadState) -> PdfDownloadState:
        if state.status == "error":
            return state
        if not state.local_path:
            return state.model_copy(update={"status": "error", "error": "No local_path from download"})

        pdf_path = Path(state.local_path)
        if not pdf_path.exists():
            return state.model_copy(update={"status": "error", "error": f"PDF not found: {pdf_path}"})

        try:
            temp_dir = tempfile.mkdtemp(prefix="zotero_md_")
            page_files = split_pdf_to_pages(pdf_path, Path(temp_dir))
            page_files_str = [str(p) for p in page_files]

            doc = pymupdf.open(pdf_path)
            total_pages = len(doc)
            doc.close()

            cache_hit = is_cached(pdf_path)

            logger.info(
                "Split {} into {} pages (temp: {}, cached: {})",
                pdf_path.name,
                total_pages,
                temp_dir,
                cache_hit,
            )

            updates: dict[str, Any] = {
                "temp_dir": temp_dir,
                "total_pages": total_pages,
                "page_files": page_files_str,
                "cache_hit": cache_hit,
            }
            if cache_hit:
                updates["markdown_path"] = str(pdf_path.with_suffix(".md"))
                updates["md_status"] = "converted"
            return state.model_copy(update=updates)
        except Exception as e:
            logger.exception("Failed to split PDF {}", state.local_path)
            return state.model_copy(update={"status": "error", "error": str(e)})

    return split_pdf


def make_convert_pages_node() -> Callable[[PdfDownloadState], Any]:
    """Return async callable for the convert_pages LangGraph node."""
    async def convert_pages(state: PdfDownloadState) -> PdfDownloadState:  # noqa: PLR0911
        if state.status == "error":
            return state.model_copy(
                update={"md_status": "error", "md_error": f"Download/split failed: {state.error}"}
            )
        if not state.local_path:
            return state.model_copy(update={"md_status": "error", "md_error": "No local_path"})
        if not state.temp_dir:
            return state.model_copy(update={"md_status": "error", "md_error": "No temp_dir from split_pdf"})

        settings = get_settings()
        api_key = settings.OPENAI_API_KEY
        base_url = settings.OPENAI_BASE_URL or None
        model = settings.LLM_MODEL
        dpi = settings.LLM_PAGE_DPI

        if not api_key:
            return state.model_copy(update={"md_status": "error", "md_error": "OPENAI_API_KEY not set"})
        if not model:
            return state.model_copy(update={"md_status": "error", "md_error": "LLM_MODEL not set"})

        client = openai.AsyncOpenAI(
            api_key=api_key,
            base_url=base_url or "https://api.openai.com/v1",
            timeout=httpx.Timeout(120.0, connect=10.0),
        )
        prompt = load_prompt()
        pdf_path = Path(state.local_path)
        md_path = pdf_path.with_suffix(".md")

        meta = read_cache_meta(pdf_path)
        cached_page_count = meta["page_count"] if meta else 0

        page_files = sorted(state.page_files)
        skipped_pages: list[int] = []
        converted_count = cached_page_count
        had_errors = False

        for i, page_file_path in enumerate(page_files, start=1):
            if i <= cached_page_count:
                logger.debug("Page {} already cached, skipping", i)
                continue

            page_pdf = Path(page_file_path)
            try:
                png_path = render_page_to_png(page_pdf, Path(state.temp_dir), dpi=dpi)
            except Exception:
                logger.warning("Failed to render page {} to PNG, skipping", i)
                skipped_pages.append(i)
                had_errors = True
                write_cache_meta(pdf_path, converted_count, skipped_pages=skipped_pages)
                continue

            try:
                md_content = await convert_page_to_md(png_path, client, model, prompt)
            except openai.OpenAIError as e:
                logger.warning("LLM error for page {}: {}. Skipping.", i, e)
                skipped_pages.append(i)
                had_errors = True
                write_cache_meta(pdf_path, converted_count, skipped_pages=skipped_pages)
                _remove_file(png_path)
                continue

            if not md_content or not md_content.strip():
                logger.warning("Empty LLM result for page {}, skipping", i)
                skipped_pages.append(i)
                had_errors = True
                write_cache_meta(pdf_path, converted_count, skipped_pages=skipped_pages)
                _remove_file(png_path)
                continue

            with md_path.open("a", encoding="utf-8") as f:
                separator = f"\n<!-- page {i} -->\n" if i > 1 else f"<!-- page {i} -->\n"
                f.write(f"{separator}{md_content}\n")

            logger.info("Converted page {}/{}", i, len(page_files))
            converted_count = i
            write_cache_meta(pdf_path, converted_count, skipped_pages=skipped_pages)

            _remove_file(page_pdf)
            _remove_file(png_path)

        if state.temp_dir:
            shutil.rmtree(state.temp_dir, ignore_errors=True)

        if had_errors and converted_count == cached_page_count:
            return state.model_copy(
                update={
                    "markdown_path": str(md_path),
                    "md_status": "error",
                    "md_error": "All pages failed to convert",
                }
            )

        return state.model_copy(
            update={"markdown_path": str(md_path), "md_status": "converted"}
        )

    return convert_pages


def _remove_file(path: Path) -> None:
    """Silently remove a file if it exists."""
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


def build_graph(client: ZoteroClient) -> CompiledStateGraph:
    graph = StateGraph(PdfDownloadState)

    graph.add_node("download_pdf", make_download_node(client))
    graph.add_node("split_pdf", make_split_pdf_node())
    graph.add_node("convert_pages", make_convert_pages_node())

    graph.add_edge(START, "download_pdf")
    graph.add_edge("download_pdf", "split_pdf")

    def route_after_split(state: PdfDownloadState) -> str:
        if state.cache_hit:
            logger.info("Cache hit for {}, skipping conversion", state.local_path)
            return END
        return "convert_pages"

    graph.add_conditional_edges(
        "split_pdf",
        route_after_split,
        {"convert_pages": "convert_pages", END: END},
    )
    graph.add_edge("convert_pages", END)

    return graph.compile()
