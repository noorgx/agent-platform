# 0005. Guardrails in code, before and after the model

Date: 2026-12-16. Status: accepted.

## Context
Prompt injection can come from the user or from a document (indirect). Small models follow injected text easily.

## Decision
- Input: block known injection phrasing and credential requests before any model call; redact Luhn-valid card numbers, IBANs and national ID numbers.
- Retrieved text: drop every paragraph that addresses the assistant; wrap passages in `<document>` tags marked as data.
- Output: remove citations to documents that were not retrieved; redact again.
- The real control is still RLS: an injected instruction cannot fetch what the user's groups cannot read.

## Consequences
- Pattern lists miss new phrasing; the red-team cases in promptfoo grow with every miss.
- A planted injection in the corpus (`office-notice`) is cleaned in every answer that retrieves it, and counted in the response.
