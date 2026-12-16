"use client";
import { useEffect, useState } from "react";
import { login, type User } from "@/lib/api";

export function useSession(initial = "alice") {
  const [userId, setUserId] = useState<string>(initial);
  const [session, setSession] = useState<{ token: string; user: User } | null>(null);
  useEffect(() => {
    const saved = localStorage.getItem("kestrel-user");
    if (saved) setUserId(saved);
  }, []);
  useEffect(() => {
    localStorage.setItem("kestrel-user", userId);
    login(userId).then(setSession).catch(() => setSession(null));
  }, [userId]);
  return { userId, setUserId, session };
}
