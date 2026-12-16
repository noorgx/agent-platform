# 0004. Scores on every answer, computed after the reply

Date: 2026-12-16. Status: accepted.

## Context
Quality must be visible per answer and per team, not only in an offline test run.

## Decision
- **Online, every answer**: a code check (all cited slugs were retrieved for this user; an answer cites at least one) plus a model judge for groundedness and relevance. Runs as a background task after the reply, so users never wait for it. Results go to `answer_audit` and to Langfuse as trace scores.
- **Offline, every change**: promptfoo, 30 cases (accuracy with citations, access rights, red team), run in CI.
- **Langfuse**: self-hosted v3 in the lab; Langfuse Cloud EU in the Azure deploy, so the platform does not run ClickHouse. Scores are posted to the public REST endpoint, because the SDK's batch ingestion was rejected by the server version used here.

## Consequences
- The judge costs money and counts against the team's budget.
- A small judge model is lenient; the citation check is the hard signal.
