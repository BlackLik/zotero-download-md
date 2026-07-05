from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Literal

from langgraph.graph import END, START, StateGraph
from loguru import logger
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


def build_graph(client: ZoteroClient) -> CompiledStateGraph:
    graph = StateGraph(PdfDownloadState)
    graph.add_node("download_pdf", make_download_node(client))
    graph.add_edge(START, "download_pdf")
    graph.add_edge("download_pdf", END)
    return graph.compile()
