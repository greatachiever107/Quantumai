"use client";
import { createContext, MutableRefObject, ReactNode, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import Shell from "@/components/Shell";

type Status = { mode: string; asOf: string | null; tickers: string[] };
const EMPTY: Status = { mode: "", asOf: null, tickers: [] };
const Ctx = createContext<{ set: (s: Status) => void; pick: MutableRefObject<(t: string) => void> } | null>(null);

/** Rendered once by app/(dashboard)/layout.tsx so the sidebar and header persist while pages change. */
export default function DashboardChrome({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>(EMPTY);
  const pick = useRef<(t: string) => void>(() => {});
  const set = useCallback((s: Status) => setStatus(s), []);
  const value = useMemo(() => ({ set, pick }), [set]);
  return (
    <Ctx.Provider value={value}>
      <Shell mode={status.mode} asOf={status.asOf} tickers={status.tickers} onPick={(t) => pick.current(t)}>{children}</Shell>
    </Ctx.Provider>
  );
}

/** Each page renders this to tell the header what data it is showing (live, demo, none) and, optionally, search targets. */
export function PageStatus({ mode, asOf = null, tickers, onPick }: { mode: string; asOf?: string | null; tickers?: string[]; onPick?: (t: string) => void }) {
  const ctx = useContext(Ctx);
  const key = (tickers ?? []).join(",");
  useEffect(() => { if (onPick && ctx) ctx.pick.current = onPick; });
  useEffect(() => {
    ctx?.set({ mode, asOf, tickers: key ? key.split(",") : [] });
  }, [ctx, mode, asOf, key]);
  useEffect(() => () => { ctx?.set(EMPTY); if (ctx) ctx.pick.current = () => {}; }, [ctx]);
  return null;
}
