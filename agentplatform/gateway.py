"""Calls to the LiteLLM gateway (OpenAI-compatible). Each team has its own virtual key with a
budget; the gateway refuses a call once the team's budget is spent."""

import json
import re
from functools import lru_cache
from pathlib import Path

import httpx

from .config import settings


class OverBudget(Exception):
    pass


@lru_cache
def team_keys() -> dict[str, str]:
    return json.loads(Path(settings.team_keys_file).read_text())


def key_for(team: str) -> str:
    return team_keys()[team]


_client = httpx.AsyncClient(timeout=120)


async def _post(path: str, key: str, body: dict) -> tuple[dict, float]:
    r = await _client.post(
        f"{settings.gateway_url}{path}", json=body, headers={"Authorization": f"Bearer {key}"}
    )
    if 400 <= r.status_code < 500 and "budget_exceeded" in r.text:  # LiteLLM answers 422 for this
        raise OverBudget(r.json().get("error", {}).get("message", "budget exceeded"))
    r.raise_for_status()
    return r.json(), float(r.headers.get("x-litellm-response-cost") or 0)


async def embed(texts: list[str], team: str = "platform") -> list[list[float]]:
    data, _ = await _post("/v1/embeddings", key_for(team), {"model": settings.embed_model, "input": texts})
    return [d["embedding"] for d in sorted(data["data"], key=lambda d: d["index"])]


async def chat(
    messages: list[dict],
    team: str,
    model: str | None = None,
    max_tokens: int = 600,
    json_mode: bool = False,
    metadata: dict | None = None,
) -> tuple[str, dict]:
    body: dict = {
        "model": model or settings.chat_model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if metadata:
        body["metadata"] = metadata
    data, cost = await _post("/v1/chat/completions", key_for(team), body)
    usage = data.get("usage", {})
    text = re.sub(
        r"<think>.*?</think>", "", data["choices"][0]["message"]["content"] or "", flags=re.DOTALL
    ).strip()
    return text, {**usage, "cost_usd": cost}
