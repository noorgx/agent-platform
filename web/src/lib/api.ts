export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8100";

export type User = { id: string; name: string; groups: string[]; team: string };
export type Citation = { slug: string; title: string };
export type Answer = {
  answer: string;
  outcome: "answered" | "refused" | "blocked" | "over_budget" | "error";
  trace_id: string;
  citations: Citation[];
  latency_ms: number;
  cost_usd: number;
  tampered_passages: number;
  ticket: { ticket_id?: number; created?: boolean } | null;
};
export type Scores = { groundedness: number | null; relevance: number | null; citation_ok: boolean | null };
export type TeamRow = {
  team: string; spend_usd: number; max_budget_usd: number | null; questions: number; answered: number;
  refused: number; blocked: number; over_budget: number; groundedness: number | null;
  relevance: number | null; citation_ok_rate: number | null; p95_latency_ms: number | null;
};

export const USERS = ["alice", "bob", "carol", "dan", "erin", "ivy"];

export async function login(user: string): Promise<{ token: string; user: User }> {
  const r = await fetch(`${API}/auth/dev-login`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ user }),
  });
  if (!r.ok) throw new Error(`login failed: ${r.status}`);
  return r.json();
}

export async function ask(token: string, question: string): Promise<Answer> {
  const r = await fetch(`${API}/chat`, {
    method: "POST",
    headers: { "content-type": "application/json", authorization: `Bearer ${token}`, "idempotency-key": crypto.randomUUID() },
    body: JSON.stringify({ question }),
  });
  const body = await r.json();
  if (r.status === 402) return body.detail as Answer;
  if (!r.ok) throw new Error(body.detail ?? `error ${r.status}`);
  return body;
}

export async function scores(token: string, traceId: string): Promise<Scores | null> {
  const r = await fetch(`${API}/answers/${traceId}`, { headers: { authorization: `Bearer ${token}` } });
  return r.ok ? r.json() : null;
}

export async function teams(token: string): Promise<TeamRow[]> {
  const r = await fetch(`${API}/admin/teams`, { headers: { authorization: `Bearer ${token}` } });
  if (r.status === 403) throw new Error("Admins only. Switch to Erin (exec).");
  if (!r.ok) throw new Error(`error ${r.status}`);
  return r.json();
}
