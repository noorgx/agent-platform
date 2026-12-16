# 0003. One LLM gateway with a budget per team

Date: 2026-12-16. Status: accepted.

## Context
Several teams share the platform. Finance wants spend per team and a hard stop, not a surprise invoice.

## Options
1. Count tokens in the app and stop at a limit: every caller (agent, judge, tool servers) must remember to count.
2. Provider-level limits: one limit for the whole organization, no per-team split.
3. **LiteLLM proxy**: one virtual key per team with `max_budget` and a 30-day period; the gateway refuses calls once spent.

## Decision
Option 3. Every model call uses the asking user's team key: planner, answer, the judge and the query embedding inside the docs server. The API turns a refusal into a clear 402 message and an audit row.

## Consequences
- Local models are priced at Claude Sonnet 5.5 list prices (USD 2 / 10 per million tokens) so caps trigger as they would in production.
- LiteLLM returns 422 with `type: budget_exceeded` (not 429); the client matches on the type.
- Model names (`chat`, `judge`, `embed`) are gateway aliases, so switching to hosted models is a config change.
