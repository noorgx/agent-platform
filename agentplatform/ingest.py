"""Load the corpus: parse front matter, chunk by section, embed through the gateway, upsert.
Idempotent: an unchanged document (same content hash) is skipped; a changed one has its chunks replaced."""

import asyncio
import hashlib
import re
import sys
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

from . import gateway
from .config import settings

FRONT = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.DOTALL)
MAX_CHARS = 900


def parse(path: Path) -> dict:
    m = FRONT.match(path.read_text(encoding="utf-8").replace("\r\n", "\n"))
    if not m:
        raise ValueError(f"{path.name}: missing front matter")
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    groups = [g.strip() for g in meta["groups"].strip("[]").split(",") if g.strip()]
    if not groups:
        raise ValueError(f"{path.name}: no groups")
    return {
        "slug": path.stem,
        "title": meta["title"],
        "owner": meta["owner"],
        "groups": groups,
        "body": m.group(2),
    }


def chunk(title: str, body: str) -> list[tuple[str, str]]:
    """Split on headings, then pack paragraphs up to MAX_CHARS. Tables stay whole."""
    out: list[tuple[str, str]] = []
    heading = title
    buf: list[str] = []

    def flush():
        if buf:
            out.append((heading, "\n\n".join(buf).strip()))
            buf.clear()

    for block in re.split(r"\n\s*\n", body.strip()):
        if block.startswith("#"):
            flush()
            heading = block.lstrip("# ").strip()
            continue
        if sum(len(b) for b in buf) + len(block) > MAX_CHARS:
            flush()
        buf.append(block)
    flush()
    return out


async def ingest(corpus: Path, url: str = settings.database_url) -> dict:
    stats = {"documents": 0, "skipped": 0, "chunks": 0}
    with psycopg.connect(url) as conn:
        register_vector(conn)
        for path in sorted(corpus.glob("*.md")):
            doc = parse(path)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            row = conn.execute(
                "SELECT content_hash FROM documents WHERE slug = %s", (doc["slug"],)
            ).fetchone()
            if row and row[0] == digest:
                stats["skipped"] += 1
                continue
            pieces = chunk(doc["title"], doc["body"])
            vectors = await gateway.embed([f"{doc['title']}: {h}\n{c}" for h, c in pieces])
            with conn.transaction():
                doc_id = conn.execute(
                    """INSERT INTO documents (slug, title, owner, allowed_groups, content_hash)
                       VALUES (%s, %s, %s, %s, %s)
                       ON CONFLICT (slug) DO UPDATE SET title = EXCLUDED.title, owner = EXCLUDED.owner,
                         allowed_groups = EXCLUDED.allowed_groups, content_hash = EXCLUDED.content_hash,
                         updated_at = now()
                       RETURNING id""",
                    (doc["slug"], doc["title"], doc["owner"], doc["groups"], digest),
                ).fetchone()[0]
                conn.execute("DELETE FROM chunks WHERE document_id = %s", (doc_id,))
                with conn.cursor() as cur:
                    cur.executemany(
                        "INSERT INTO chunks (document_id, ord, heading, content, embedding) VALUES (%s,%s,%s,%s,%s)",
                        [(doc_id, i, h, c, v) for i, ((h, c), v) in enumerate(zip(pieces, vectors))],
                    )
            stats["documents"] += 1
            stats["chunks"] += len(pieces)
    return stats


if __name__ == "__main__":
    print(asyncio.run(ingest(Path(sys.argv[1] if len(sys.argv) > 1 else "corpus"))))
