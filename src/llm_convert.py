"""LLM page-to-markdown conversion using OpenAI-compatible API."""

from __future__ import annotations

import asyncio
import base64
from typing import TYPE_CHECKING

import openai
from loguru import logger
from tenacity import RetryError, retry, retry_if_exception_type, stop_after_attempt, wait_exponential

if TYPE_CHECKING:
    from pathlib import Path

    from openai.types.chat import ChatCompletion


@retry(
    wait=wait_exponential(multiplier=1, min=2, max=60),
    stop=stop_after_attempt(3),
    retry=retry_if_exception_type((openai.APIConnectionError, openai.InternalServerError, openai.RateLimitError)),
)
async def _call_llm_api(
    client: openai.AsyncOpenAI,
    model: str,
    messages: list[dict[str, object]],
) -> ChatCompletion:
    return await client.chat.completions.create(model=model, messages=messages)


async def convert_page_to_md(
    image_path: Path,
    client: openai.AsyncOpenAI,
    model: str,
    prompt: str,
) -> str:
    """Send a PNG page image to LLM and return Markdown.

    Reads the image, encodes as base64, sends to the API.
    Retries up to 3 times on transient errors.

    Returns:
        Extracted Markdown text on success, "" on transient failure
        (I/O errors, network issues, rate limits).

    Raises:
        openai.OpenAIError: On non-retryable API errors (auth, bad request, etc.)
        ValueError: On other unexpected errors.
    """
    try:
        image_data = await asyncio.to_thread(image_path.read_bytes)
    except OSError as e:
        logger.warning("Failed to read image {}: {}", image_path, e)
        return ""
    image_b64 = base64.b64encode(image_data).decode()
    messages = [
        {"role": "system", "content": prompt},
        {
            "role": "user",
            "content": [
                # PDF pages are always extracted as PNG by the rendering pipeline
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}"}},
            ],
        },
    ]
    try:
        response = await _call_llm_api(client, model, messages)
    except RetryError as e:
        logger.warning("LLM conversion failed for {}: {}", image_path, e.last_attempt.exception())
        return ""
    if not response.choices:
        logger.warning("LLM returned empty choices for {}", image_path)
        return ""
    content = response.choices[0].message.content
    if content is None:
        logger.warning("LLM returned None content for {}", image_path)
        return ""
    return content
