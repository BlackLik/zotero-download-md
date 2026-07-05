from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Literal

from langgraph.graph import END, START, StateGraph
from loguru import logger
from markitdown import MarkItDown
from pydantic import BaseModel

from src.config import get_settings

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
        except Exception as e:  # noqa: BLE001
            logger.exception("Failed to copy {}", state.item_key)
            return state.model_copy(update={"status": "error", "error": str(e)})

    return download_pdf


def make_convert_node() -> Callable[[PdfDownloadState], PdfDownloadState]:
    converter = MarkItDown()

    def convert_to_markdown(state: PdfDownloadState) -> PdfDownloadState:
        if state.status == "error":
            return state.model_copy(update={"md_status": "error", "md_error": f"Download failed: {state.error}"})

        if not state.local_path:
            return state.model_copy(update={"md_status": "error", "md_error": "No local_path from download"})

        pdf_path = Path(state.local_path)
        md_path = pdf_path.with_suffix(".md")

        if md_path.exists() and md_path.stat().st_size > 0:
            logger.warning("Skipping markdown {} — already exists", md_path)
            return state.model_copy(update={"markdown_path": str(md_path), "md_status": "skipped"})

        try:
            result = converter.convert(str(pdf_path))
            markdown_text = result.markdown

            if not markdown_text or not markdown_text.strip():
                logger.warning("Empty markdown from {} — scanned PDF?", pdf_path.name)
                return state.model_copy(
                    update={
                        "md_status": "error",
                        "md_error": f"Empty conversion result for {pdf_path.name} (likely scanned PDF)",
                    }
                )

            md_path.write_text(markdown_text, encoding="utf-8")
            logger.info("Converted {} → {}", pdf_path.name, md_path.name)
            return state.model_copy(update={"markdown_path": str(md_path), "md_status": "converted"})
        except Exception as e:  # noqa: BLE001
            logger.exception("Failed to convert {}", pdf_path)
            return state.model_copy(update={"md_status": "error", "md_error": str(e)})

    return convert_to_markdown


def build_graph(client: ZoteroClient) -> CompiledStateGraph:
    graph = StateGraph(PdfDownloadState)
    graph.add_node("download_pdf", make_download_node(client))
    graph.add_node("convert_to_markdown", make_convert_node())
    graph.add_edge(START, "download_pdf")
    graph.add_edge("download_pdf", "convert_to_markdown")
    graph.add_edge("convert_to_markdown", END)
    return graph.compile()
