"""Tests for llm_convert — LLM page-to-markdown conversion."""

import base64
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import openai
import pytest

from src.llm_convert import convert_page_to_md


def _api_error(msg: str = "test error") -> openai.APIConnectionError:
    return openai.APIConnectionError(message=msg, request=httpx.Request("POST", "http://localhost"))


@pytest.mark.asyncio
async def test_convert_page_to_md_success(tmp_path):
    png = tmp_path / "test.png"
    png.write_bytes(b"\x89PNG fake image data")

    mock_client = MagicMock()
    mock_choice = MagicMock()
    mock_choice.message.content = "# Title\n\nSome markdown content"
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

    result = await convert_page_to_md(png, mock_client, "gpt-4o", "Extract markdown content")

    assert result == "# Title\n\nSome markdown content"
    mock_client.chat.completions.create.assert_awaited_once()


@pytest.mark.asyncio
@patch("asyncio.sleep", new_callable=AsyncMock)
async def test_retry_fails_twice_succeeds_third(mock_sleep, tmp_path):
    png = tmp_path / "test.png"
    png.write_bytes(b"\x89PNG fake image data")

    mock_client = MagicMock()
    mock_choice = MagicMock()
    mock_choice.message.content = "# Recovered"
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]

    mock_client.chat.completions.create = AsyncMock(
        side_effect=[_api_error("fail 1"), _api_error("fail 2"), mock_response]
    )

    result = await convert_page_to_md(png, mock_client, "gpt-4o", "Extract markdown content")

    assert result == "# Recovered"
    assert mock_client.chat.completions.create.await_count == 3


@pytest.mark.asyncio
@patch("asyncio.sleep", new_callable=AsyncMock)
async def test_all_retries_exhausted(mock_sleep, tmp_path):
    png = tmp_path / "test.png"
    png.write_bytes(b"\x89PNG fake image data")

    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock(side_effect=_api_error("persistent error"))

    result = await convert_page_to_md(png, mock_client, "gpt-4o", "Extract markdown content")

    assert result == ""
    assert mock_client.chat.completions.create.await_count == 3


@pytest.mark.asyncio
async def test_image_encoding(tmp_path):
    png_data = b"\x89PNG\x0d\x0a\x1a\x0a" + b"test content bytes"
    png = tmp_path / "test.png"
    png.write_bytes(png_data)

    mock_client = MagicMock()
    mock_choice = MagicMock()
    mock_choice.message.content = "# ok"
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

    await convert_page_to_md(png, mock_client, "gpt-4o", "Extract markdown content")

    mock_client.chat.completions.create.assert_awaited_once()
    call_args = mock_client.chat.completions.create.await_args
    assert call_args
    messages = call_args.kwargs["messages"]
    assert messages[0] == {"role": "system", "content": "Extract markdown content"}
    user_content = messages[1]["content"]
    image_block = user_content[0]
    url = image_block["image_url"]["url"]

    expected_b64 = base64.b64encode(png_data).decode()
    assert url == f"data:image/png;base64,{expected_b64}"


@pytest.mark.asyncio
async def test_null_content_returns_empty_string(tmp_path):
    png = tmp_path / "test.png"
    png.write_bytes(b"\x89PNG fake image data")

    mock_client = MagicMock()
    mock_choice = MagicMock()
    mock_choice.message.content = None
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

    result = await convert_page_to_md(png, mock_client, "gpt-4o", "Extract markdown content")
    mock_client.chat.completions.create.assert_awaited_once()
    assert result == ""


@pytest.mark.asyncio
async def test_non_api_error_propagates(tmp_path):
    png = tmp_path / "test.png"
    png.write_bytes(b"\x89PNG fake image data")

    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock(side_effect=ValueError("boom"))

    with pytest.raises(ValueError, match="boom"):
        await convert_page_to_md(png, mock_client, "gpt-4o", "Extract markdown content")


@pytest.mark.asyncio
async def test_non_retryable_api_error_propagates(tmp_path):
    png = tmp_path / "test.png"
    png.write_bytes(b"\x89PNG fake image data")

    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock(
        side_effect=openai.AuthenticationError(message="bad key", body={}, response=MagicMock())
    )

    with pytest.raises(openai.AuthenticationError):
        await convert_page_to_md(png, mock_client, "gpt-4o", "Extract markdown content")


@pytest.mark.asyncio
async def test_oserror_returns_empty_string(tmp_path):
    png = tmp_path / "nonexistent.png"

    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock()

    result = await convert_page_to_md(png, mock_client, "gpt-4o", "Extract markdown content")

    assert result == ""
    mock_client.chat.completions.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_empty_choices_returns_empty_string(tmp_path):
    png = tmp_path / "test.png"
    png.write_bytes(b"\x89PNG fake image data")

    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.choices = []
    mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

    result = await convert_page_to_md(png, mock_client, "gpt-4o", "Extract markdown content")

    mock_client.chat.completions.create.assert_awaited_once()
    assert result == ""
