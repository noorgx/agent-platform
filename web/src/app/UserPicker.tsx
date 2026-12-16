"use client";
import { USERS, type User } from "@/lib/api";

export function UserPicker({ userId, onChange, user }: { userId: string; onChange: (u: string) => void; user?: User }) {
  return (
    <div className="space-y-2">
      <label className="block text-xs font-medium uppercase tracking-wide text-zinc-500" htmlFor="user">Signed in as</label>
      <select id="user" value={userId} onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm">
        {USERS.map((u) => <option key={u} value={u}>{u}</option>)}
      </select>
      {user && (
        <div className="space-y-1 text-sm">
          <div className="font-medium">{user.name}</div>
          <div className="flex flex-wrap gap-1">
            {user.groups.map((g) => (
              <span key={g} className="rounded bg-zinc-100 px-1.5 py-0.5 text-xs text-zinc-700">{g}</span>
            ))}
          </div>
          <div className="text-xs text-zinc-500">Budget: {user.team} team</div>
        </div>
      )}
    </div>
  );
}
