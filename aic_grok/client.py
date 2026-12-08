"""Minimal xAI Responses API client: one call, no retries, standard library only.

The API key is read from the XAI_API_KEY environment variable. It is never
printed, logged, or written to disk.
"""
from __future__ import annotations

import http.client
import json
import os
import urllib.error
import urllib.request

API_URL = "https://api.x.ai/v1/responses"
DEFAULT_MODEL = "grok-4.7"
DEFAULT_TIMEOUT_SECONDS = 90


class GrokApiError(RuntimeError):
    pass


def extract_output(payload: dict) -> str:
    """Join the output_text parts of assistant message items. Reasoning items are skipped."""
    if not isinstance(payload, dict):
        raise GrokApiError("API response payload must be a JSON object")
    if "output" not in payload:
        return ""
    output = payload["output"]
    if not isinstance(output, list):
        raise GrokApiError("API response 'output' must be a list")
    parts: list[str] = []
    for item in output:
        if not isinstance(item, dict):
            raise GrokApiError("API response output item must be an object")
        if item.get("type") != "message":
            continue
        content = item.get("content")
        if not isinstance(content, list):
            raise GrokApiError("API response message 'content' must be a list")
        for block in content:
            if not isinstance(block, dict):
                raise GrokApiError("API response content block must be an object")
            if block.get("type") == "output_text":
                text = block.get("text")
                if not isinstance(text, str):
                    raise GrokApiError("API response output_text 'text' must be a string")
                parts.append(text)
    return "".join(parts)


def call_responses(prompt: str, *, model: str = DEFAULT_MODEL, api_key: str | None = None,
                   timeout: int | float = DEFAULT_TIMEOUT_SECONDS) -> dict:
    if not isinstance(prompt, str) or not prompt.strip():
        raise GrokApiError("prompt must be a non-empty string")
    if not isinstance(model, str) or not model.strip():
        raise GrokApiError("model must be a non-empty string")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise GrokApiError("timeout must be a positive number of seconds")

    raw_key = api_key if api_key is not None else os.environ.get("XAI_API_KEY", "")
    if not isinstance(raw_key, str) or not raw_key.strip():
        raise GrokApiError("XAI_API_KEY is not set")
    key = raw_key.strip()

    body = json.dumps({"model": model, "input": prompt}).encode("utf-8")
    request = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            raw_bytes = response.read()
    except urllib.error.HTTPError as exc:
        # Status only: error bodies can echo request data.
        raise GrokApiError(f"HTTP {exc.code} from xAI Responses API") from None
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
        raise GrokApiError(f"transport error: {type(exc).__name__}") from None

    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GrokApiError(f"malformed response payload: {type(exc).__name__}") from None
    if not isinstance(payload, dict):
        raise GrokApiError("API response payload must be a JSON object")

    return {"status": status, "model": payload.get("model", model), "id": payload.get("id"),
            "output_text": extract_output(payload), "usage": payload.get("usage")}
