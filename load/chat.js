// k6: concurrent employees asking real questions through the whole path
// (guards, planner, MCP search with RLS, answer model, gateway, audit).
import http from "k6/http";
import { check } from "k6";
import { Trend, Counter } from "k6/metrics";

const API = __ENV.API || "http://host.docker.internal:8100";
const USERS = ["alice", "bob", "carol", "dan", "erin"];
const QUESTIONS = [
  "How many days of annual leave do I get?",
  "What is the hotel limit per night in a capital city?",
  "How many office days are required?",
  "What should I do if I lose my laptop?",
  "Who approves expense claims above EUR 1,000?",
  "When is the fire drill?",
  "How do I get software installed?",
  "What is the parental leave for the primary carer?",
];
const answerMs = new Trend("answer_ms", true);
const outcomes = new Counter("outcomes");

export const options = {
  scenarios: { employees: { executor: "constant-vus", vus: Number(__ENV.VUS || 8), duration: __ENV.DURATION || "90s" } },
  thresholds: { http_req_failed: ["rate<0.01"], answer_ms: ["p(95)<15000"] },
};

export function setup() {
  const tokens = {};
  for (const u of USERS) {
    tokens[u] = http.post(`${API}/auth/dev-login`, JSON.stringify({ user: u }),
      { headers: { "content-type": "application/json" } }).json("token");
  }
  return tokens;
}

export default function (tokens) {
  const user = USERS[(__VU + __ITER) % USERS.length];
  const q = QUESTIONS[Math.floor(Math.random() * QUESTIONS.length)];
  const r = http.post(`${API}/chat`, JSON.stringify({ question: q }), {
    headers: { "content-type": "application/json", authorization: `Bearer ${tokens[user]}` }, timeout: "120s",
  });
  const ok = check(r, { "200": (x) => x.status === 200, "has answer": (x) => !!x.json("answer") });
  if (ok) {
    answerMs.add(r.timings.duration);
    outcomes.add(1, { outcome: r.json("outcome") });
  }
}
