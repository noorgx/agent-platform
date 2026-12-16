"""HTTP API: sign-in (dev issuer), chat, scores, and the admin view of spend and quality per team."""

import asyncio
import hashlib
import os
import time
import uuid
from typing import Annotated

import httpx
import jwt
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import evals, gateway, identity, tracing
from .agent import graph
from .config import settings
from .db import pool

app = FastAPI(title="Kestrel agent platform", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:3010").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
DEV_LOGIN = os.environ.get("ENABLE_DEV_LOGIN", "true") == "true"
ADMIN_GROUPS = {"exec"}
_background: set[asyncio.Task] = set()


class LoginIn(BaseModel):
    user: str


class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=4000)


def current(authorization: str = Header(default="")) -> tuple[identity.User, str]:
    token = authorization.removeprefix("Bearer ").strip()
    try:
        return identity.verify_user_token(token), token
    except jwt.PyJWTError as e:
        raise HTTPException(401, "invalid or expired token") from e


Who = Annotated[tuple[identity.User, str], Depends(current)]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/.well-known/jwks.json")
def jwks():
    return identity.jwks()


@app.post("/auth/dev-login")
def dev_login(body: LoginIn):
    if not DEV_LOGIN:
        raise HTTPException(404)
    user = identity.USERS.get(body.user)
    if user is None:
        raise HTTPException(404, "unknown user")
    return {"token": identity.issue_user_token(user), "user": user.__dict__}


@app.get("/me")
def me(who: Who):
    return who[0].__dict__


def _audit(row: dict):
    with pool(settings.database_url).connection() as conn:
        conn.execute(
            """INSERT INTO answer_audit (trace_id, user_id, team, question_hash, outcome, cost_usd, latency_ms, cited_docs)
               VALUES (%(trace_id)s, %(user_id)s, %(team)s, %(qh)s, %(outcome)s, %(cost)s, %(latency)s, %(cited)s)
               ON CONFLICT (trace_id) DO NOTHING""",
            row,
        )


def _audit_scores(trace_id: str, s: dict, cost: float):
    with pool(settings.database_url).connection() as conn:
        conn.execute(
            """UPDATE answer_audit SET groundedness = %s, relevance = %s, citation_ok = %s,
                        cost_usd = cost_usd + %s WHERE trace_id = %s""",
            (s.get("groundedness"), s.get("relevance"), s.get("citation_ok"), cost, trace_id),
        )


async def _score(trace_id: str, question: str, result: dict, team: str):
    retrieved = [p["slug"] for p in result.get("passages", [])]
    refused = result.get("outcome") != "answered"
    action = bool((result.get("ticket") or {}).get("ticket_id"))
    s = {"citation_ok": evals.citation_check(result["answer"], retrieved, refused, action)}
    cost = 0.0
    if not refused and not action:
        try:
            j = await evals.judge(question, result["answer"], result.get("passages", []), team)
            s.update(groundedness=j["groundedness"], relevance=j["relevance"])
            cost = j["judge_cost_usd"]
        except gateway.OverBudget:
            pass
    await asyncio.to_thread(_audit_scores, trace_id, s, cost)
    for name in ("citation_ok", "groundedness", "relevance"):
        tracing.score(trace_id, name, s.get(name))
    tracing.flush()


@app.post("/chat")
async def chat(body: ChatIn, who: Who, idempotency_key: str | None = Header(default=None)):
    user, token = who
    started = time.perf_counter()
    request_id = idempotency_key or uuid.uuid4().hex
    with tracing.trace("chat", user.id, user.team, body.question) as (span, lf_trace_id):
        trace_id = lf_trace_id or uuid.uuid4().hex
        try:
            result = await graph.ainvoke(
                {
                    "user": user,
                    "user_token": token,
                    "question": body.question,
                    "request_id": request_id,
                    "cost_usd": 0.0,
                }
            )
        except gateway.OverBudget:
            result = {
                "outcome": "over_budget",
                "cost_usd": 0.0,
                "answer": f"The {user.team} team has used its AI budget for this period. Ask your team lead.",
            }
        if span is not None:
            span.update(output={"answer": result["answer"], "outcome": result["outcome"]})
    latency = int((time.perf_counter() - started) * 1000)
    passages = result.get("passages", [])
    cited = [c for c in dict.fromkeys(p["slug"] for p in passages) if f"[{c}]" in result["answer"]]
    await asyncio.to_thread(
        _audit,
        {
            "trace_id": trace_id,
            "user_id": user.id,
            "team": user.team,
            "outcome": result["outcome"],
            "qh": hashlib.sha256(body.question.encode()).hexdigest()[:16],
            "cost": result.get("cost_usd", 0.0),
            "latency": latency,
            "cited": cited,
        },
    )
    if result["outcome"] in ("answered", "refused"):
        task = asyncio.create_task(_score(trace_id, body.question, result, user.team))
        _background.add(task)
        task.add_done_callback(_background.discard)
    titles = {p["slug"]: p["title"] for p in passages}
    status = 402 if result["outcome"] == "over_budget" else 200
    payload = {
        "answer": result["answer"],
        "outcome": result["outcome"],
        "trace_id": trace_id,
        "citations": [{"slug": c, "title": titles[c]} for c in cited],
        "latency_ms": latency,
        "cost_usd": round(result.get("cost_usd", 0.0), 6),
        "tampered_passages": result.get("tampered", 0),
        "ticket": result.get("ticket"),
    }
    if status != 200:
        raise HTTPException(status, payload)
    return payload


@app.get("/answers/{trace_id}")
def answer_scores(trace_id: str, who: Who):
    with pool(settings.database_url).connection() as conn:
        row = conn.execute(
            """SELECT user_id, outcome, groundedness, relevance, citation_ok, cost_usd
                                FROM answer_audit WHERE trace_id = %s""",
            (trace_id,),
        ).fetchone()
    if row is None or row[0] != who[0].id:
        raise HTTPException(404)
    return {
        "outcome": row[1],
        "groundedness": None if row[2] is None else float(row[2]),
        "relevance": None if row[3] is None else float(row[3]),
        "citation_ok": row[4],
        "cost_usd": float(row[5]),
    }


@app.get("/admin/teams")
async def teams(who: Who):
    if not ADMIN_GROUPS & set(who[0].groups):
        raise HTTPException(403, "admins only")
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get(
            f"{settings.gateway_url}/team/list",
            headers={"Authorization": f"Bearer {settings.gateway_master_key}"},
        )
        r.raise_for_status()
        budgets = {t["team_alias"]: t for t in r.json() if t.get("team_alias")}
    with pool(settings.database_url).connection() as conn:
        rows = conn.execute("""
            SELECT team, count(*), count(*) FILTER (WHERE outcome = 'answered'),
                   count(*) FILTER (WHERE outcome = 'refused'), count(*) FILTER (WHERE outcome = 'blocked'),
                   count(*) FILTER (WHERE outcome = 'over_budget'), avg(groundedness), avg(relevance),
                   avg(citation_ok::int), percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms)
              FROM answer_audit WHERE created_at > now() - interval '30 days' GROUP BY team""").fetchall()
    stats = {r[0]: r for r in rows}
    out = []
    for team in sorted(set(budgets) | set(stats)):
        b, s = budgets.get(team, {}), stats.get(team)
        out.append(
            {
                "team": team,
                "spend_usd": round(b.get("spend") or 0, 4),
                "max_budget_usd": b.get("max_budget"),
                "budget_duration": b.get("budget_duration"),
                "questions": s[1] if s else 0,
                "answered": s[2] if s else 0,
                "refused": s[3] if s else 0,
                "blocked": s[4] if s else 0,
                "over_budget": s[5] if s else 0,
                "groundedness": None if not s or s[6] is None else round(float(s[6]), 3),
                "relevance": None if not s or s[7] is None else round(float(s[7]), 3),
                "citation_ok_rate": None if not s or s[8] is None else round(float(s[8]), 3),
                "p95_latency_ms": None if not s or s[9] is None else int(s[9]),
            }
        )
    return out
