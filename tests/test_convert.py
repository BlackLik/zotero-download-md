from typing import TYPE_CHECKING, Literal
from unittest.mock import MagicMock, patch

import pytest

from src.graph import PdfDownloadState, make_convert_node

if TYPE_CHECKING:
    from pathlib import Path

MINIMAL_PDF = (
    b"%PDF-1.0\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj "
    b"3 0 obj<</Type/Page/MediaBox[0 0 3 3]/Parent 2 0 R>>endobj\nxref\n0 4\n0000000000 65535 f \n"
    b"0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n"
    b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n190\n%%EOF"
)


def _state_with_pdf(
    tmp_path: Path,
    filename: str = "test.pdf",
    status: Literal["pending", "downloaded", "skipped", "error"] = "downloaded",
) -> PdfDownloadState:
    """Create a state with a real PDF file on disk."""
    pdf_path = tmp_path / filename
    pdf_path.write_bytes(MINIMAL_PDF)
    return PdfDownloadState(
        item_key="ABC123",
        filename=filename,
        local_path=str(pdf_path),
        status=status,
    )


def test_convert_pdf_creates_markdown(tmp_path):
    """PDF существует → .md файл создан рядом с PDF, содержимое непустое."""
    with patch("src.graph.MarkItDown") as mock_md:
        mock_result = MagicMock()
        mock_result.markdown = "# Hello\n\nThis is converted markdown."
        mock_md.return_value.convert.return_value = mock_result

        convert = make_convert_node()
        state = _state_with_pdf(tmp_path)
        result = convert(state)

    assert result.md_status == "converted"
    md_path = tmp_path / "test.md"
    assert md_path.exists()
    assert md_path.read_text(encoding="utf-8") == "# Hello\n\nThis is converted markdown."
    assert result.markdown_path == str(md_path)


def test_convert_skips_existing_markdown(tmp_path):
    """.md файл уже существует → статус skipped, содержимое не перезаписано."""
    convert = make_convert_node()
    state = _state_with_pdf(tmp_path)

    md_path = tmp_path / "test.md"
    md_path.write_text("existing content", encoding="utf-8")

    result = convert(state)

    assert result.md_status == "skipped"
    assert result.markdown_path == str(md_path)
    assert md_path.read_text(encoding="utf-8") == "existing content"


def test_convert_error_when_no_pdf(tmp_path):
    """local_path указывает на несуществующий файл → md_status == error."""
    with patch("src.graph.MarkItDown") as mock_md:
        mock_md.return_value.convert.side_effect = FileNotFoundError("No such file")

        convert = make_convert_node()
        state = PdfDownloadState(
            item_key="ABC123",
            filename="missing.pdf",
            local_path=str(tmp_path / "missing.pdf"),
            status="downloaded",
        )
        result = convert(state)

    assert result.md_status == "error"
    assert result.md_error is not None
    assert not (tmp_path / "missing.md").exists()


def test_convert_propagates_download_error():
    """Download stage вернул error → convert не запускается, md_status == error."""
    convert = make_convert_node()
    state = PdfDownloadState(
        item_key="ABC123",
        filename="test.pdf",
        status="error",
        error="Source file not found",
    )

    result = convert(state)

    assert result.md_status == "error"
    assert result.md_error is not None
    assert "Download failed" in result.md_error


def test_convert_pdf_with_spaces_in_name(tmp_path):
    """my paper (2024).pdf → my paper (2024).md, пробелы и спецсимволы не ломают конвертацию."""
    with patch("src.graph.MarkItDown") as mock_md:
        mock_result = MagicMock()
        mock_result.markdown = "# My Paper\n\nContent here."
        mock_md.return_value.convert.return_value = mock_result

        convert = make_convert_node()
        filename = "my paper (2024).pdf"
        state = _state_with_pdf(tmp_path, filename=filename)
        result = convert(state)

    assert result.md_status == "converted"
    md_path = tmp_path / "my paper (2024).md"
    assert md_path.exists()
    assert md_path.read_text(encoding="utf-8") == "# My Paper\n\nContent here."


@pytest.mark.parametrize("markdown_text", ["", "  \n  ", "\t"])
def test_convert_empty_result_sets_error(tmp_path, markdown_text):
    """MarkItDown.convert() возвращает пустую/whitespace строку → md_status == error, .md файл НЕ создан."""
    with patch("src.graph.MarkItDown") as mock_md:
        mock_result = MagicMock()
        mock_result.markdown = markdown_text
        mock_md.return_value.convert.return_value = mock_result

        convert = make_convert_node()
        state = _state_with_pdf(tmp_path)
        result = convert(state)

    assert result.md_status == "error"
    assert result.md_error is not None
    assert "Empty conversion" in result.md_error
    assert not (tmp_path / "test.md").exists()
