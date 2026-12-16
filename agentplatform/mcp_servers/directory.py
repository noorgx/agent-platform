"""People directory tool server: names, roles, offices, managers. No pay data lives here."""

import asyncio

from ..db import as_groups
from .common import build, caller, run

server = build("directory", "mcp-directory", "Look up colleagues: role, department, office and manager.")


@server.tool()
async def find_people(query: str) -> list[dict]:
    """Find colleagues by name, department or title (case-insensitive, partial match)."""
    who = caller()

    def q():
        with as_groups(who["groups"]) as conn:
            rows = conn.execute(
                """SELECT p.name, p.email, p.department, p.title, p.office, m.name
                     FROM people p LEFT JOIN people m ON m.id = p.manager_id
                    WHERE p.name ILIKE %(q)s OR p.department ILIKE %(q)s OR p.title ILIKE %(q)s
                    ORDER BY p.name LIMIT 10""",
                {"q": f"%{query.strip()}%"},
            ).fetchall()
        return [dict(zip(["name", "email", "department", "title", "office", "manager"], r)) for r in rows]

    return await asyncio.to_thread(q)


if __name__ == "__main__":
    run(server)
