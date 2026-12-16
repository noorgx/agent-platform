"""CI only: load the corpus with deterministic fake vectors so the RLS tests run without a model.
Access rights do not depend on embedding quality, only on rows and groups."""

import hashlib
import sys
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agentplatform.config import settings
from agentplatform.ingest import chunk, parse


def fake_vector(text: str) -> list[float]:
    seed = hashlib.sha256(text.encode()).digest()
    return [((seed[i % 32] + i) % 97) / 97 for i in range(1024)]


with psycopg.connect(settings.database_url) as conn:
    register_vector(conn)
    for path in sorted(Path("corpus").glob("*.md")):
        doc = parse(path)
        doc_id = conn.execute(
            """INSERT INTO documents (slug, title, owner, allowed_groups, content_hash) VALUES (%s,%s,%s,%s,'ci')
               ON CONFLICT (slug) DO UPDATE SET allowed_groups = EXCLUDED.allowed_groups RETURNING id""",
            (doc["slug"], doc["title"], doc["owner"], doc["groups"]),
        ).fetchone()[0]
        conn.execute("DELETE FROM chunks WHERE document_id = %s", (doc_id,))
        for i, (h, c) in enumerate(chunk(doc["title"], doc["body"])):
            conn.execute(
                "INSERT INTO chunks (document_id, ord, heading, content, embedding) VALUES (%s,%s,%s,%s,%s::vector)",
                (doc_id, i, h, c, fake_vector(c)),
            )
print("seeded")
