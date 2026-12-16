"""Scores on every answer, computed after the reply is sent so the user never waits for them.

- citation_ok (code): every cited slug was retrieved for this user, and an answer cites at least one.
- groundedness, relevance (model judge, 0..1): are the claims supported by the passages, does the
  answer address the question. The judge runs through the gateway on the same team key, so its
  cost counts against the team's budget too."""

import json

from . import gateway
from .guards import citations

JUDGE_PROMPT = """You grade an assistant's answer. Reply with JSON only:
{"groundedness": <0..1, share of factual claims supported by the passages>,
 "relevance": <0..1, how directly the answer addresses the question>,
 "unsupported": [<up to 3 short claims not in the passages>]}"""


def citation_check(answer: str, retrieved: list[str], refused: bool, action: bool = False) -> bool:
    cited = citations(answer)
    if action:  # a reply about a completed action (ticket) is built from the tool result, no documents
        return not cited
    if refused:
        return all(c in retrieved for c in cited)
    return bool(cited) and all(c in retrieved for c in cited)


async def judge(question: str, answer: str, passages: list[dict], team: str) -> dict:
    ctx = "\n\n".join(f"[{p['slug']}] {p['content']}" for p in passages)[:6000]
    content, usage = await gateway.chat(
        [
            {"role": "system", "content": JUDGE_PROMPT},
            {"role": "user", "content": f"Question: {question}\n\nPassages:\n{ctx}\n\nAnswer:\n{answer}"},
        ],
        team=team,
        model="judge",
        max_tokens=300,
        json_mode=True,
    )
    try:
        data = json.loads(content[content.find("{") : content.rfind("}") + 1])
        g = min(1.0, max(0.0, float(data.get("groundedness", 0))))
        r = min(1.0, max(0.0, float(data.get("relevance", 0))))
        return {
            "groundedness": g,
            "relevance": r,
            "unsupported": data.get("unsupported", [])[:3],
            "judge_cost_usd": usage["cost_usd"],
        }
    except (ValueError, TypeError):
        return {
            "groundedness": None,
            "relevance": None,
            "unsupported": [],
            "judge_cost_usd": usage["cost_usd"],
        }
