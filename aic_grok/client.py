"""Minimal xAI Responses API client: one call, no retries, standard library only.

The API key is read from the XAI_API_KEY environment variable. It is never
printed, logged, or written to disk.
"""
from __future__ import annotations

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
    parts = []
    for item in payload.get("output", []):
        if item.get("type") != "message":
            continue
        for block in item.get("content", []):
            if block.get("type") == "output_text":
                parts.append(block.get("text", ""))
    return "".join(parts)


def call_responses(prompt: str, *, model: str = DEFAULT_MODEL, api_key: str | None = None,
                   timeout: int = DEFAULT_TIMEOUT_SECONDS) -> dict:
    key = api_key if api_key is not None else os.environ.get("XAI_API_KEY", "")
    if not key:
        raise GrokApiError("XAI_API_KEY is not set")
    body = json.dumps({"model": model, "input": prompt}).encode("utf-8")
    request = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # Status only: error bodies can echo request data.
        raise GrokApiError(f"HTTP {exc.code} from xAI Responses API") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise GrokApiError(f"transport error: {type(exc).__name__}") from None
    return {"status": status, "model": payload.get("model", model), "id": payload.get("id"),
            "output_text": extract_output(payload), "usage": payload.get("usage")}
