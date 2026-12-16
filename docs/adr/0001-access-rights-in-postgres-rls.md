# 0001. Access rights enforced by Postgres row-level security

Date: 2026-12-16. Status: accepted.

## Context
Agents answer from documents with different audiences (all staff, HR, finance, engineering, sales, exec). One leak of salary bands or an acquisition plan ends trust in the whole platform.

## Options
1. **Filter in the agent**: retrieve broadly, drop chunks the user may not see. Any bug, prompt or new tool path leaks.
2. **Filter in the retriever code**: a `WHERE groups && $1` in every query. Better, but every new query must remember it.
3. **Row-level security**: policies on `documents`, `chunks` and `tickets`. The tool server runs as `app_reader` (no `BYPASSRLS`) and sets `app.groups` per transaction from a verified token.
4. **Separate index per group**: simple isolation, but documents shared by two groups are duplicated and re-embedded.

## Decision
Option 3. Unset groups mean an empty array, so a missing setting returns nothing (fail closed). Settings are transaction-local, so a pooled connection carries nothing to the next caller. A missing document and a forbidden one get the same "not found" answer.

## Consequences
- 11 tests run against the real database: group boundaries, shared documents, no leak between pooled transactions, no writes from the reader role, tickets visible only to their owner.
- HNSW scans with a row filter can return fewer than k rows; `hnsw.iterative_scan = relaxed_order` (pgvector 0.8) keeps k.
- Ingestion runs as the owner role, outside RLS.
