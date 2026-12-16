"""Document search tool server. Runs every query as the caller's groups, so row-level security
decides what comes back; this code has no access check of its own to get wrong."""

import asyncio

from ..db import as_groups
from ..gateway import embed
from .common import build, caller, run

server = build("docs", "mcp-docs", "Search company documents the caller is allowed to read. Cite by slug.")

HYBRID = """
WITH q AS (SELECT %(emb)s::vector AS e,
                  replace(plainto_tsquery('english', %(q)s)::text, '&', '|')::tsquery AS t),
vec AS (SELECT c.id, row_number() OVER (ORDER BY c.embedding <=> q.e) AS r
          FROM chunks c, q ORDER BY c.embedding <=> q.e LIMIT 20),
kw AS (SELECT c.id, row_number() OVER (ORDER BY ts_rank(c.tsv, q.t) DESC) AS r
         FROM chunks c, q WHERE c.tsv @@ q.t ORDER BY ts_rank(c.tsv, q.t) DESC LIMIT 20),
fused AS (SELECT id, sum(1.0 / (60 + r)) AS s FROM (SELECT * FROM vec UNION ALL SELECT * FROM kw) u GROUP BY id)
SELECT d.slug, d.title, c.heading, c.content, round(f.s::numeric, 5)
  FROM fused f JOIN chunks c ON c.id = f.id JOIN documents d ON d.id = c.document_id
 ORDER BY f.s DESC LIMIT %(k)s
"""


def search_sync(groups: list[str], query: str, emb: list[float], k: int) -> list[dict]:
    with as_groups(groups) as conn:
        conn.execute("SET LOCAL hnsw.iterative_scan = relaxed_order")  # keep k results under the RLS filter
        rows = conn.execute(HYBRID, {"emb": emb, "q": query, "k": k}).fetchall()
    return [
        {"slug": s, "title": t, "heading": h, "content": c, "score": float(sc)} for s, t, h, c, sc in rows
    ]


@server.tool()
async def search_documents(query: str, k: int = 6) -> list[dict]:
    """Hybrid (vector + keyword) search over documents the caller may read. Returns passages with slugs."""
    who = caller()
    k = max(1, min(k, 10))
    emb = (await embed([query], team=who["team"]))[0]
    return await asyncio.to_thread(search_sync, who["groups"], query, emb, k)


@server.tool()
async def get_document(slug: str) -> dict:
    """Full text of one document, if the caller may read it."""
    who = caller()

    def load():
        with as_groups(who["groups"]) as conn:
            doc = conn.execute("SELECT id, title FROM documents WHERE slug = %s", (slug,)).fetchone()
            if doc is None:
                return {"error": "not found"}  # same answer for missing and forbidden: no existence leak
            parts = conn.execute(
                "SELECT heading, content FROM chunks WHERE document_id = %s ORDER BY ord", (doc[0],)
            ).fetchall()
            return {"slug": slug, "title": doc[1], "text": "\n\n".join(f"## {h}\n{c}" for h, c in parts)}

    return await asyncio.to_thread(load)


if __name__ == "__main__":
    run(server)
