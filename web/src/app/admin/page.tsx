"use client";
import { useEffect, useState } from "react";
import { teams, type TeamRow } from "@/lib/api";
import { UserPicker } from "../UserPicker";
import { useSession } from "../useSession";

function pct(v: number | null) {
  return v == null ? "-" : `${Math.round(v * 100)}%`;
}

export default function Admin() {
  const { userId, setUserId, session } = useSession("erin");
  const [rows, setRows] = useState<TeamRow[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!session) return;
    const load = () => teams(session.token).then((r) => { setRows(r); setError(""); }).catch((e) => setError(String(e.message ?? e)));
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [session]);

  return (
    <div className="grid gap-6 md:grid-cols-[240px_1fr]">
      <aside><UserPicker userId={userId} onChange={setUserId} user={session?.user} /></aside>
      <section className="space-y-4">
        <div>
          <h1 className="text-lg font-semibold">Teams: spend, caps and answer quality</h1>
          <p className="text-sm text-zinc-500">Last 30 days. Spend comes from the gateway; scores from the per-answer evals.</p>
        </div>
        {error && <div className="rounded border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">{error}</div>}
        {!error && (
          <div className="overflow-x-auto rounded-lg border border-zinc-200 bg-white">
            <table className="w-full text-sm">
              <thead className="border-b border-zinc-200 bg-zinc-50 text-left text-xs uppercase tracking-wide text-zinc-500">
                <tr>
                  <th className="px-3 py-2">Team</th><th className="px-3 py-2">Spend vs cap</th>
                  <th className="px-3 py-2 text-right">Questions</th><th className="px-3 py-2 text-right">Answered</th>
                  <th className="px-3 py-2 text-right">Not found</th><th className="px-3 py-2 text-right">Blocked</th>
                  <th className="px-3 py-2 text-right">Over cap</th><th className="px-3 py-2 text-right">Grounded</th>
                  <th className="px-3 py-2 text-right">Citations ok</th><th className="px-3 py-2 text-right">p95</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => {
                  const used = r.max_budget_usd ? Math.min(1, r.spend_usd / r.max_budget_usd) : 0;
                  const bar = used >= 1 ? "bg-red-500" : used > 0.8 ? "bg-amber-500" : "bg-emerald-500";
                  return (
                    <tr key={r.team} className="border-b border-zinc-100 last:border-0">
                      <td className="px-3 py-2 font-medium">{r.team}</td>
                      <td className="w-56 px-3 py-2">
                        <div className="h-2 rounded bg-zinc-100"><div className={`h-2 rounded ${bar}`} style={{ width: `${used * 100}%` }} /></div>
                        <div className="mt-1 text-xs text-zinc-500">${r.spend_usd.toFixed(4)} of ${r.max_budget_usd?.toFixed(3) ?? "-"}</div>
                      </td>
                      <td className="px-3 py-2 text-right tabular-nums">{r.questions}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{r.answered}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{r.refused}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{r.blocked}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{r.over_budget}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{pct(r.groundedness)}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{pct(r.citation_ok_rate)}</td>
                      <td className="whitespace-nowrap px-3 py-2 text-right tabular-nums">{r.p95_latency_ms ? `${(r.p95_latency_ms / 1000).toFixed(1)} s` : "-"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
