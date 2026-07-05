from __future__ import annotations

import shutil
from pathlib import Path
from urllib.parse import unquote, urlparse

import httpx
from loguru import logger
from pydantic import BaseModel
from pyzotero import zotero
from tenacity import retry, stop_after_attempt, wait_exponential

from src.config import get_settings


def _discover_local_library_id(base_url: str) -> str:
    """Query local Zotero to find the actual user library ID."""
    try:
        resp = httpx.get(f"{base_url}/api/users/0/items", params={"limit": 1}, timeout=10)
        resp.raise_for_status()
    except httpx.ConnectError as e:
        msg = f"Cannot reach local Zotero at {base_url}. Is Zotero running?"
        raise RuntimeError(msg) from e
    except httpx.HTTPStatusError as e:
        msg = f"Local Zotero returned HTTP {e.response.status_code}"
        raise RuntimeError(msg) from e

    try:
        items = resp.json()
        return str(items[0]["library"]["id"])
    except (KeyError, IndexError) as e:
        msg = "Local Zotero library is empty — cannot discover library ID. Set ZOTERO_LIBRARY_ID manually."
        raise RuntimeError(msg) from e


class PdfAttachment(BaseModel):
    item_key: str
    filename: str
    parent_key: str | None = None
    collection_path: str = ""
    source_path: Path | None = None


class ZoteroClient:
    def __init__(self) -> None:
        settings = get_settings()
        library_id = settings.ZOTERO_LIBRARY_ID
        if not library_id:
            library_id = _discover_local_library_id(settings.ZOTERO_LOCAL_URL)
            logger.info("Auto-discovered local Zotero library ID: {}", library_id)
        self._library_id = library_id
        # api_key="" is correct for local mode — no authentication needed
        self.zot = zotero.Zotero(
            library_id,
            settings.ZOTERO_LIBRARY_TYPE,
            api_key="",
            locale=settings.ZOTERO_LOCALE,
            local=True,
        )
        self._collections_cache: dict[str, str] | None = None

    def ping(self) -> str:
        """Check connection. Returns library_id."""
        self.zot.top(limit=1)
        return self._library_id

    def _load_collections(self) -> dict[str, str]:
        """Load all collections and cache as {key: full_path}."""
        if self._collections_cache is not None:
            return self._collections_cache
        collections = self.zot.everything(self.zot.collections())
        coll_map = {c["key"]: c["data"] for c in collections}
        path_cache: dict[str, str] = {}

        def build_path(key: str, visited: set[str] | None = None) -> str:
            if visited is None:
                visited = set()
            if key in visited:
                msg = f"Circular collection reference: {key}"
                raise ValueError(msg)
            visited.add(key)
            if key in path_cache:
                return path_cache[key]
            data = coll_map[key]
            name = data["name"].replace("/", "_")
            parent = data.get("parentCollection")
            if parent and parent is not False:
                parent_path = build_path(parent, visited)
                path_cache[key] = f"{parent_path}/{name}" if parent_path else name
            else:
                path_cache[key] = name
            return path_cache[key]

        for key in coll_map:
            build_path(key)
        self._collections_cache = path_cache
        return path_cache

    def _parse_pdf_items(
        self, attachments: list[dict],
    ) -> tuple[list[PdfAttachment], set[str]]:
        """Extract PDF attachments and collect unique parent keys."""
        pdfs: list[PdfAttachment] = []
        parent_keys: set[str] = set()

        for item in attachments:
            data = item["data"]
            if data.get("contentType") != "application/pdf":
                continue
            source_path = None
            links = item.get("links", {})
            enclosure = links.get("enclosure", {})
            href = enclosure.get("href", "")
            if href.startswith("file://"):
                parsed = urlparse(href)
                source_path = Path(unquote(parsed.path))
            parent_key = data.get("parentItem")
            if parent_key:
                parent_keys.add(parent_key)
            pdfs.append(
                PdfAttachment(
                    item_key=data["key"],
                    filename=data.get("filename", f"{data['key']}.pdf"),
                    parent_key=parent_key,
                    source_path=source_path,
                )
            )
        return pdfs, parent_keys

    def _resolve_parents(  # noqa: C901
        self, pdfs: list[PdfAttachment], parent_keys: set[str],
    ) -> None:
        """Resolve collection paths for each PDF via targeted parent lookups."""
        item_lookup: dict[str, dict] = {}
        if parent_keys:
            parent_keys_list = list(parent_keys)
            # Zotero API supports up to 50 item keys per request
            batch_size = 50
            for i in range(0, len(parent_keys_list), batch_size):
                batch = parent_keys_list[i:i + batch_size]
                try:
                    items = self.zot.everything(self.zot.items(itemKey=",".join(batch)))
                    for item in items:
                        item_lookup[item["key"]] = item
                except Exception as e:  # noqa: BLE001
                    logger.warning("Batch parent items fetch failed: {}", e)

        coll_paths: dict[str, str] | None = None
        orphan_count = 0

        for pdf in pdfs:
            if pdf.parent_key:
                parent = item_lookup.get(pdf.parent_key)
                if parent:
                    parent_collections = parent["data"].get("collections", [])
                    if parent_collections:
                        if coll_paths is None:
                            coll_paths = self._load_collections()
                        pdf.collection_path = coll_paths.get(parent_collections[0], "")
                else:
                    orphan_count += 1

        if orphan_count:
            logger.warning("Orphan attachments: {} (parent items not found)", orphan_count)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
    def _fetch_attachments(self) -> list[dict]:
        return self.zot.everything(self.zot.items(itemType="attachment"))

    def get_all_pdfs(self) -> list[PdfAttachment]:
        """Fetch all PDF attachments via local API."""
        attachments = self._fetch_attachments()
        pdfs, parent_keys = self._parse_pdf_items(attachments)
        self._resolve_parents(pdfs, parent_keys)
        return pdfs

    def _copy_pdf(self, source_path: Path, target_dir: Path, filename: str) -> Path:
        """Copy PDF from Zotero storage to target_dir."""
        target_dir.mkdir(parents=True, exist_ok=True)
        target_file = target_dir / filename
        shutil.copy2(source_path, target_file)
        return target_file
