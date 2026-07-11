import asyncio

from loguru import logger

from src.graph import PdfDownloadState, build_graph
from src.zotero_client import ZoteroClient


def run() -> None:
    asyncio.run(_run_async())


async def _run_async() -> None:
    client = ZoteroClient()
    try:
        library_id = client.ping()
    except Exception as e:
        msg = "Cannot connect to local Zotero. Is Zotero running?"
        raise RuntimeError(msg) from e

    logger.info("Connected to local Zotero, library: {}", library_id)
    pdfs = client.get_all_pdfs()
    logger.info("Found {} PDF attachments", len(pdfs))

    graph = build_graph(client)

    for i, pdf in enumerate(pdfs, 1):
        logger.info("[{}/{}] Processing {} ({})", i, len(pdfs), pdf.filename, pdf.item_key)
        initial_state = PdfDownloadState(
            item_key=pdf.item_key,
            filename=pdf.filename,
            parent_key=pdf.parent_key,
            collection_path=pdf.collection_path,
            source_path=pdf.source_path,
        )
        result = await graph.ainvoke(initial_state.model_dump())
        logger.info(
            "  → download: {} ({}), markdown: {}",
            result["status"],
            result.get("local_path", result.get("error", "")),
            result.get("md_status", "n/a"),
        )
