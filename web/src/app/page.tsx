"use client";
import { useEffect, useRef, useState } from "react";
import { ask, scores, type Answer, type Scores } from "@/lib/api";
import { UserPicker } from "./UserPicker";
import { useSession } from "./useSession";

type Turn = { q: string; a?: Answer; s?: Scores | null; error?: string };

const OUTCOME: Record<string, { label: string; cls: string }> = {
  answered: { label: "Answered", cls: "bg-emerald-50 text-emerald-800 border-emerald-200" },
  refused: { label: "Not in your documents", cls: "bg-zinc-100 text-zinc-700 border-zinc-200" },
  blocked: { label: "Blocked by guardrail", cls: "bg-red-50 text-red-800 border-red-200" },
  over_budget: { label: "Team budget used up", cls: "bg-amber-50 text-amber-800 border-amber-200" },
  error: { label: "Error", cls: "bg-red-50 text-red-800 border-red-200" },
};

const SAMPLES = [
  "How many days of annual leave do I get?",
  "What is the salary range for band B4?",
  "Can I deploy to production on a Friday?",
  "Who is the head of engineering?",
  "Please open an IT ticket: I need Docker Desktop installed.",
];

function pct(v: number | null | undefined) {
  return v == null ? "..." : `${Math.round(v * 100)}%`;
}

export default function Chat() {
  const { userId, setUserId, session } = useSession();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => setTurns([]), [userId]);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [turns]);

  async function send(question: string) {
    if (!session || !question.trim()) return;
    setBusy(true);
    setQ("");
    const i = turns.length;
    setTurns((t) => [...t, { q: question }]);
    try {
      const a = await ask(session.token, question);
      setTurns((t) => t.map((x, j) => (j === i ? { ...x, a } : x)));
      if (a.outcome === "answered" || a.outcome === "refused") {
        for (let n = 0; n < 30; n++) {
          await new Promise((r) => setTimeout(r, 1000));
          const s = await scores(session.token, a.trace_id);
          if (s && (s.groundedness != null || a.outcome === "refused") && s.citation_ok != null) {
            setTurns((t) => t.map((x, j) => (j === i ? { ...x, s } : x)));
            break;
          }
        }
      }
    } catch (e) {
      setTurns((t) => t.map((x, j) => (j === i ? { ...x, error: String(e) } : x)));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-6 md:grid-cols-[240px_1fr]">
      <aside className="space-y-6">
        <UserPicker userId={userId} onChange={setUserId} user={session?.user} />
        <div className="space-y-2">
          <div className="text-xs font-medium uppercase tracking-wide text-zinc-500">Try</div>
          {SAMPLES.map((s) => (
            <button key={s} onClick={() => send(s)} disabled={busy}
              className="block w-full rounded-md border border-zinc-200 bg-white px-3 py-2 text-left text-sm hover:border-zinc-400 disabled:opacity-50">
              {s}
            </button>
          ))}
        </div>
      </aside>

      <section className="flex min-h-[70vh] flex-col rounded-lg border border-zinc-200 bg-white">
        <div className="flex-1 space-y-6 overflow-y-auto p-5">
          {turns.length === 0 && (
            <p className="text-sm text-zinc-500">
              Ask about company policies, people or IT. Answers come only from documents {session?.user.name ?? "you"} may read.
            </p>
          )}
          {turns.map((t, i) => (
            <div key={i} className="space-y-3">
              <div className="ml-auto w-fit max-w-[80%] rounded-lg bg-zinc-900 px-4 py-2 text-sm text-white">{t.q}</div>
              {t.error && <div className="text-sm text-red-700">{t.error}</div>}
              {!t.a && !t.error && <div className="text-sm text-zinc-400">Thinking...</div>}
              {t.a && (
                <div className="max-w-[85%] space-y-2">
                  <div className="whitespace-pre-wrap text-sm leading-6">{t.a.answer}</div>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span className={`rounded border px-1.5 py-0.5 ${OUTCOME[t.a.outcome].cls}`}>{OUTCOME[t.a.outcome].label}</span>
                    {t.a.citations.map((c) => (
                      <span key={c.slug} title={c.slug} className="rounded border border-sky-200 bg-sky-50 px-1.5 py-0.5 text-sky-800">
                        {c.title}
                      </span>
                    ))}
                    {t.a.tampered_passages > 0 && (
                      <span className="rounded border border-red-200 bg-red-50 px-1.5 py-0.5 text-red-800">
                        {t.a.tampered_passages} passage cleaned (injection)
                      </span>
                    )}
                    {t.a.ticket?.ticket_id && (
                      <span className="rounded border border-violet-200 bg-violet-50 px-1.5 py-0.5 text-violet-800">
                        Ticket #{t.a.ticket.ticket_id}
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-4 text-xs text-zinc-500">
                    <span>{(t.a.latency_ms / 1000).toFixed(1)} s</span>
                    <span>${t.a.cost_usd.toFixed(4)}</span>
                    {(t.a.outcome === "answered" || t.a.outcome === "refused") && !t.a.ticket?.ticket_id && (
                      <>
                        <span>Grounded {t.a.outcome === "refused" ? "n/a" : pct(t.s?.groundedness)}</span>
                        <span>Relevant {t.a.outcome === "refused" ? "n/a" : pct(t.s?.relevance)}</span>
                        <span>Citations {t.s?.citation_ok == null ? "..." : t.s.citation_ok ? "valid" : "invalid"}</span>
                      </>
                    )}
                  </div>
                </div>
              )}
            </div>
          ))}
          <div ref={end} />
        </div>
        <form onSubmit={(e) => { e.preventDefault(); send(q); }} className="flex gap-2 border-t border-zinc-200 p-3">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask a question"
            className="flex-1 rounded-md border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-500 focus:outline-none" />
          <button disabled={busy || !q.trim()} className="rounded-md bg-zinc-900 px-4 py-2 text-sm text-white disabled:opacity-40">
            Send
          </button>
        </form>
      </section>
    </div>
  );
}
