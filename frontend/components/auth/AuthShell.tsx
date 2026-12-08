import Link from "next/link";
import type { ReactNode } from "react";
import Logo from "@/components/Logo";

export default function AuthShell({ title, subtitle, children, footer }: { title: string; subtitle?: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[0.9fr_1.1fr]">
      <aside className="hidden flex-col justify-between bg-forest p-12 text-ivory lg:flex">
        <Link href="/" aria-label="QUANTORA home" ><Logo descriptor inverse /></Link>
        <div><p className="font-display text-3xl font-extrabold leading-tight text-ivory">Evidence before opinion.</p>
          <p className="mt-4 max-w-sm text-sm leading-relaxed text-ivory/75">Volatility forecasts, risk analytics and backtests, scored against simple baselines and published either way.</p></div>
        <p className="text-xs text-ivory/60">Educational analytics only. Not financial advice.</p>
      </aside>
      <main id="main" className="flex items-center justify-center px-5 py-12">
        <div className="w-full max-w-md">
          <Link href="/" aria-label="QUANTORA home" className="mb-8 block lg:hidden"><Logo /></Link>
          <h1 className="text-3xl font-extrabold">{title}</h1>
          {subtitle && <p className="mt-2 text-sm text-fg2">{subtitle}</p>}
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-6 text-sm text-fg2">{footer}</div>}
        </div>
      </main>
    </div>
  );
}

export const inputCls = "w-full rounded-lg border border-line bg-panel px-3 py-2.5 text-sm outline-none focus:border-brand";
export const labelCls = "mb-1.5 block text-sm font-medium";
export function Alert({ kind, children }: { kind: "error" | "ok" | "info"; children: ReactNode }) {
  const c = { error: "border-down/40 bg-down/10 text-down", ok: "border-up/40 bg-up/10 text-up", info: "border-line bg-panel text-fg2" }[kind];
  return <div role={kind === "error" ? "alert" : "status"} className={`mb-5 rounded-lg border px-3.5 py-3 text-sm ${c}`}>{children}</div>;
}
