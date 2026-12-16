"""Calls from the agent to the MCP tool servers, each with its own exchanged token."""

import json

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from .config import settings
from .gateway import OverBudget
from .identity import exchange_for_tool

SERVERS = {
    "docs": (settings.mcp_docs_url, "mcp-docs"),
    "directory": (settings.mcp_directory_url, "mcp-directory"),
    "tickets": (settings.mcp_tickets_url, "mcp-tickets"),
}


class ToolError(Exception):
    pass


async def call(server: str, tool: str, args: dict, user_token: str):
    url, audience = SERVERS[server]
    token = exchange_for_tool(user_token, audience)
    http = httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=60)
    async with http, Client(streamable_http_client(url, http_client=http)) as client:
        result = await client.call_tool(tool, args)
    if getattr(result, "is_error", None) or getattr(result, "isError", False):
        message = " ".join(getattr(c, "text", "") for c in result.content)
        if "budget" in message.lower():  # the tool's own model call (query embedding) hit the team cap
            raise OverBudget(message)
        raise ToolError(message)
    structured = getattr(result, "structuredContent", None) or getattr(result, "structured_content", None)
    if structured is not None:
        return structured.get("result", structured)
    text = "".join(getattr(c, "text", "") for c in result.content)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text
