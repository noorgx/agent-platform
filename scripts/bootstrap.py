"""One-time setup, safe to rerun: signing key, gateway teams with budgets, one virtual key per team.
Writes secrets/team-keys.json (gitignored)."""

import json
import os
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agentplatform.identity import ensure_signing_key

GATEWAY = os.environ.get("GATEWAY_URL", "http://localhost:4000")
MASTER = {"Authorization": f"Bearer {os.environ.get('GATEWAY_MASTER_KEY', 'sk-master-lab-only')}"}
# Monthly budgets in USD. "pilot" is tiny on purpose, to show the cap. "platform" pays for ingestion.
BUDGETS = {
    "engineering": 5.0,
    "finance": 5.0,
    "hr": 5.0,
    "sales": 5.0,
    "exec": 10.0,
    "pilot": 0.003,
    "platform": 2.0,
}

ensure_signing_key("secrets/signing.pem")
out = Path("secrets/team-keys.json")
keys = json.loads(out.read_text()) if out.exists() else {}
with httpx.Client(base_url=GATEWAY, headers=MASTER, timeout=30) as c:
    teams = {t["team_alias"]: t for t in c.get("/team/list").raise_for_status().json() if t.get("team_alias")}
    for alias, budget in BUDGETS.items():
        if alias not in teams:
            teams[alias] = (
                c.post(
                    "/team/new",
                    json={
                        "team_alias": alias,
                        "max_budget": budget,
                        "budget_duration": "30d",
                        "models": ["chat", "judge", "embed"],
                    },
                )
                .raise_for_status()
                .json()
            )
        if alias not in keys:
            keys[alias] = (
                c.post(
                    "/key/generate",
                    json={
                        "team_id": teams[alias]["team_id"],
                        "key_alias": f"{alias}-agent",
                        "metadata": {"purpose": "agent runtime"},
                    },
                )
                .raise_for_status()
                .json()["key"]
            )
out.write_text(json.dumps(keys, indent=1))
print(f"teams: {len(teams)}, keys written to {out}")
