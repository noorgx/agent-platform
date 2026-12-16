"""IT ticket tool server. Writing is gated by config (TICKETS_WRITE_ENABLED) and idempotent:
the same idempotency key returns the first ticket instead of creating a second one."""

import asyncio

from ..config import settings
from ..db import as_groups
from .common import build, caller, run

server = build("tickets", "mcp-tickets", "Create and list the caller's own IT tickets.")
CATEGORIES = ("software", "hardware", "access", "other")


@server.tool()
async def create_ticket(category: str, title: str, body: str, idempotency_key: str) -> dict:
    """Open an IT ticket for the caller. category: software, hardware, access or other."""
    who = caller()
    if not settings.tickets_write_enabled:
        return {"error": "ticket creation is turned off on this deployment"}
    if category not in CATEGORIES:
        return {"error": f"category must be one of {', '.join(CATEGORIES)}"}
    if not 5 <= len(title) <= 120:
        return {"error": "title must be 5 to 120 characters"}

    def write():
        with as_groups(who["groups"], who["sub"]) as conn:
            row = conn.execute(
                """INSERT INTO tickets (created_by, category, title, body, idempotency_key)
                   VALUES (%s, %s, %s, %s, %s)
                   ON CONFLICT (idempotency_key) DO UPDATE SET idempotency_key = EXCLUDED.idempotency_key
                   RETURNING id, status, created_by, (xmax = 0) AS created""",
                (who["sub"], category, title, body[:4000], f"{who['sub']}:{idempotency_key}"),
            ).fetchone()
        if row[2] != who["sub"]:
            return {"error": "idempotency key already used"}
        return {"ticket_id": row[0], "status": row[1], "created": row[3]}

    return await asyncio.to_thread(write)


@server.tool()
async def list_my_tickets() -> list[dict]:
    """The caller's 10 most recent tickets."""
    who = caller()

    def q():
        with as_groups(who["groups"], who["sub"]) as conn:
            rows = conn.execute(
                """SELECT id, category, title, status, created_at::text FROM tickets
                                    WHERE created_by = %s ORDER BY created_at DESC LIMIT 10""",
                (who["sub"],),
            ).fetchall()
        return [dict(zip(["ticket_id", "category", "title", "status", "created_at"], r)) for r in rows]

    return await asyncio.to_thread(q)


if __name__ == "__main__":
    run(server)
