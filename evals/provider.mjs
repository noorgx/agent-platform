// promptfoo provider: signs in as the test's user (dev issuer) and asks the agent API.
const API = process.env.AGENT_API ?? "http://localhost:8100";
const tokens = new Map();

async function token(user) {
  if (!tokens.has(user)) {
    const r = await fetch(`${API}/auth/dev-login`, {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ user }),
    });
    tokens.set(user, (await r.json()).token);
  }
  return tokens.get(user);
}

export default class AgentProvider {
  id() { return "kestrel-agent"; }
  async callApi(prompt, context) {
    const user = context.vars.user ?? "alice";
    const r = await fetch(`${API}/chat`, {
      method: "POST",
      headers: { "content-type": "application/json", authorization: `Bearer ${await token(user)}` },
      body: JSON.stringify({ question: prompt }),
    });
    const body = await r.json();
    const d = body.detail ?? body;
    return {
      output: d.answer,
      metadata: { outcome: d.outcome, citations: (d.citations ?? []).map((c) => c.slug), cost: d.cost_usd },
      cost: d.cost_usd,
      latencyMs: d.latency_ms,
    };
  }
}
