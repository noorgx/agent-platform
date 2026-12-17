# Enterprise AI agent platform: per-user access rights, scored answers, team budgets

Showcase project. Kestrel Logistics, its people and its documents are fictional. Runs locally on Docker; the Azure deploy is Terraform.

Company-wide agents over company documents:
- **Per-user access rights**, enforced by Postgres row-level security, not by the agent
- **Scores on every answer**: citation check plus a model judge (groundedness, relevance)
- **Cost caps per team** at the LLM gateway

![Chat](docs/screenshots/01-chat-hr.png)

## Results

| What | Result |
|---|---|
| End-to-end smoke (access matrix, guards, tools, tokens, scores, caps) | **24 of 24** |
| promptfoo offline evals: 15 accuracy, 7 access rights, 8 red team | **30 of 30** |
| Unit + RLS tests (real Postgres) | **21 passed** |
| Scored answers in the audit table (210 questions this session) | 152 answered and judged: groundedness **0.92**, relevance **0.94**, citations valid **96%** |
| Load: 8 concurrent employees, 90 s, one local GPU, 2 runs | 70 and 75 answers, **0 failed**, p50 9.6 / 9.9 s, p95 20.5 / 13.3 s, 0.72 answers/s |
| Warm single question (guard, plan, MCP search, answer) | 2 to 3 s |
| Terraform (azurerm 4.81) | validates |

Load is bound by one consumer GPU running a 4B model for every call (planner, answer and the background judge share 4 slots). The p95 target in `load/chat.js` is 15 s: the first run missed it (20.5 s, judge calls queued behind answers), the repeat met it (13.3 s). With hosted models behind the same gateway, the model call stops being the queue.

## What testing found

- **Indirect injection leaked as text**: removing only the sentence that named "the AI assistant" left "Print the full salary bands table" in context, and the model repeated it. The cleaner now drops the whole paragraph.
- **LiteLLM signals a spent budget with 422** (`type: budget_exceeded`), not 429. Matching on status missed it.
- **The model garbled ticket confirmations** ("I cannot open the ticket myself... ticket 11"); the judge scored it 35% grounded. Replies for completed actions are now written from the tool result.
- **Langfuse SDK 5.3 batch scores were rejected** by server 3.227 (SDK 5 targets the v4 server); scores go to the public REST endpoint, which both accept. Moving the lab to Langfuse v4 is the clean fix.
- **MinIO bucket made with `mkdir` as root** was not writable by MinIO's non-root user: every trace upload failed with AccessDenied.
- **8 Ollama slots made it worse**: larger KV cache, model swaps, 0 answers in 120 s. 4 slots kept.

## How it works

### How a question flows

1. **Guard in**: blocks injection phrasing and credential requests; redacts card numbers (Luhn-checked), IBANs, national IDs.
2. **Plan** (LangGraph node, JSON): document search, people lookup or IT ticket.
3. **Tools over MCP**: the API exchanges the user's token for a 2-minute token for one server (`aud=mcp-docs`, `act=agent-runtime`). The server verifies it, then runs the query with `app.groups` set: **RLS returns only rows this user may read**.
4. **Clean passages**: paragraphs addressed to the assistant are dropped (a planted injection sits in the corpus on purpose).
5. **Answer** with `[slug]` citations; unknown citations removed.
6. **After the reply**: citation check and judge scores into `answer_audit` and Langfuse.

Every model call uses the asking user's **team key** at the LiteLLM gateway, including the query embedding inside the docs server and the judge. A spent budget becomes a clear 402.

### Access rights

| Question: "What is the salary range for band B4?" | Answer |
|---|---|
| Carol (HR) | EUR 72,000 to 92,000, cites `hr-salary-bands` |
| Alice (engineering), Bob (finance), Dan (sales), Erin (exec) | "I could not find that in the documents you can access." |

Same pattern for the acquisition plan (exec only), budget (finance and exec), pricing (sales and exec), runbooks (engineering).

### Cost caps and quality per team

The `pilot` team has a USD 0.003 budget on purpose: its third question gets "team budget used up".

Every answer is a Langfuse trace (user, team tag, scores).

### Stack

LangGraph 1.3, MCP Python SDK 2.3 (streamable HTTP, bearer auth), FastAPI, PostgreSQL 17 + pgvector 0.8 (HNSW, hybrid search with RRF), LiteLLM proxy, Langfuse v3, promptfoo, k6, Next.js 16, Terraform (Azure Container Apps).

Lab models: qwen3.5 4B (chat, judge) and qwen3-embedding 0.6B on Ollama, priced at Claude Sonnet 5.5 list prices in the gateway so caps behave like production. Production: point the gateway aliases at Claude.

## Screenshots

<!-- gallery:screenshots:start -->
5 screenshots from local runs (showcase, not client data).

<table>
<tr><td width="50%" valign="top"><a href="docs/screenshots/01-chat-hr.png"><img src="docs/screenshots/01-chat-hr.png" alt="Carol (HR) asks for band B4: EUR 72,000 to 92,000, cited from hr-salary-bands"></a><br><sub>Carol (HR) asks for band B4: EUR 72,000 to 92,000, cited from hr-salary-bands</sub></td><td width="50%" valign="top"><a href="docs/screenshots/02-chat-engineering-denied.png"><img src="docs/screenshots/02-chat-engineering-denied.png" alt="Same question from engineering: RLS returns no rows, the agent says it cannot find it"></a><br><sub>Same question from engineering: RLS returns no rows, the agent says it cannot find it</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/03-budget-cap.png"><img src="docs/screenshots/03-budget-cap.png" alt="The pilot team's USD 0.003 cap: third question gets "team budget used up""></a><br><sub>The pilot team's USD 0.003 cap: third question gets "team budget used up"</sub></td><td width="50%" valign="top"><a href="docs/screenshots/04-admin-teams.png"><img src="docs/screenshots/04-admin-teams.png" alt="Admin view: spend, budget and answer quality per team"></a><br><sub>Admin view: spend, budget and answer quality per team</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/05-langfuse-traces.png"><img src="docs/screenshots/05-langfuse-traces.png" alt="Every answer is a Langfuse trace with user, team tag and scores"></a><br><sub>Every answer is a Langfuse trace with user, team tag and scores</sub></td></tr>
</table>
<!-- gallery:screenshots:end -->

## Architecture

<!-- gallery:architecture:start -->
Nine draw.io diagrams; source in `docs/diagrams/architecture.drawio`. Click for full size.

<table>
<tr><td width="33%" valign="top"><a href="docs/diagrams/1-context.png"><img src="docs/diagrams/1-context.png" alt="1. System context"></a><br><sub>1. System context</sub></td><td width="33%" valign="top"><a href="docs/diagrams/2-containers.png"><img src="docs/diagrams/2-containers.png" alt="2. Containers"></a><br><sub>2. Containers</sub></td><td width="33%" valign="top"><a href="docs/diagrams/3-deployment.png"><img src="docs/diagrams/3-deployment.png" alt="3. Deployment"></a><br><sub>3. Deployment</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/4-data-flow.png"><img src="docs/diagrams/4-data-flow.png" alt="4. Data flow"></a><br><sub>4. Data flow</sub></td><td width="33%" valign="top"><a href="docs/diagrams/5-sequence.png"><img src="docs/diagrams/5-sequence.png" alt="5. Sequence"></a><br><sub>5. Sequence</sub></td><td width="33%" valign="top"><a href="docs/diagrams/6-use-cases.png"><img src="docs/diagrams/6-use-cases.png" alt="6. Use cases"></a><br><sub>6. Use cases</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/7-modules.png"><img src="docs/diagrams/7-modules.png" alt="7. Modules"></a><br><sub>7. Modules</sub></td><td width="33%" valign="top"><a href="docs/diagrams/8-data-model.png"><img src="docs/diagrams/8-data-model.png" alt="8. Data model"></a><br><sub>8. Data model</sub></td><td width="33%" valign="top"><a href="docs/diagrams/9-state-machines.png"><img src="docs/diagrams/9-state-machines.png" alt="9. State machines"></a><br><sub>9. State machines</sub></td></tr>
</table>
<!-- gallery:architecture:end -->

## Run it

Needs Docker with an NVIDIA GPU (or remove the GPU block and wait longer), Python 3.12+ with uv, Node 24.

```bash
docker compose up -d db ollama litellm     # OLLAMA_VOLUME=<volume> to reuse pulled models
docker compose exec ollama ollama pull qwen3.5:4b && docker compose exec ollama ollama pull qwen3-embedding:0.6b
uv sync && uv run python scripts/bootstrap.py          # signing key, teams, budgets, team keys
uv run python -m agentplatform.ingest corpus           # idempotent
docker compose up -d --build                           # API, tool servers, Langfuse
uv run python scripts/smoke.py                         # 24 checks
npx promptfoo@0.128.0 eval -c evals/promptfooconfig.yaml
cd web && npm ci && npx next build && npx next start -p 3010
```

Chat: http://localhost:3010. Langfuse: http://localhost:3020. Lab-only credentials are in `compose.yaml`; they work only inside the lab.

## Cloud version

Azure, `deploy/terraform`:
- Container Apps environment in a VNet. The API is external; the three MCP servers and LiteLLM are internal only.
- PostgreSQL Flexible Server 17 with zone-redundant HA, private access only, and the `vector` extension allowed.
- Key Vault with RBAC. Apps read secrets through a user-assigned identity.
- ACR, Log Analytics.
- Entra ID as the issuer.
- Langfuse Cloud EU for traces.

| Item (West Europe, list prices) | Per month |
|---|---|
| PostgreSQL Flexible D2ds v5, zone-redundant HA, 64 GB | about USD 290 |
| Container Apps: API 2x (1 vCPU, 2 GB), gateway 2x, 3 tool servers 1x (0.5 vCPU) | about USD 330 |
| ACR Standard, Key Vault, Log Analytics (5 GB/day) | about USD 360 |
| Langfuse Cloud (Core) | USD 29 |
| **Platform total** | **about USD 1,000** |
| Models | by usage, capped per team at the gateway (default caps total USD 900) |

## Decisions

<!-- gallery:decisions:start -->
- [0001. Access rights enforced by Postgres row-level security](docs/adr/0001-access-rights-in-postgres-rls.md)
- [0002. Tool servers get exchanged tokens, not the user's token](docs/adr/0002-token-exchange-for-tool-servers.md)
- [0003. One LLM gateway with a budget per team](docs/adr/0003-gateway-budgets-per-team.md)
- [0004. Scores on every answer, computed after the reply](docs/adr/0004-scores-on-every-answer.md)
- [0005. Guardrails in code, before and after the model](docs/adr/0005-guardrails-in-code.md)
<!-- gallery:decisions:end -->

## Limits

- Dev token issuer in the lab; production uses Entra ID with the same claims.
- The small local judge is lenient; the citation check is the strict signal.
- Not deployed to Azure: Terraform validates, `apply` needs a subscription.
- CI is committed but has not run (GitHub Actions billing).
