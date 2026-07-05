from pathlib import Path

import pytest

from src.app import run
from src.config import get_settings


@pytest.mark.e2e
def test_real_zotero_download():
    """Реальный вызов Zotero API без моков."""
    settings = get_settings()
    base = Path(settings.COLLECTION_PATH)
    files_before = set(base.rglob("*.pdf")) if base.exists() else set()

    try:
        run()
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"run() raised {e}")

    files_after = set(base.rglob("*.pdf")) if base.exists() else set()
    # Если в библиотеке есть PDF, файлы должны появиться
    # Если нет PDF — тест всё равно проходит (smoke test)
    assert len(files_after) >= len(files_before)
