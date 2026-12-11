"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ReactNode, useState } from "react";
import { BarChart3, Coins, Cpu, Landmark, FlaskConical, LayoutDashboard, Menu, Moon, Newspaper, Search, Settings, Star, Sun, TrendingUp, Wallet, X } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import Logo, { LogoMark } from "@/components/Logo";
import UserMenu from "@/components/auth/UserMenu";
import { useTheme } from "@/lib/theme";

const NAV: [string, string, LucideIcon, string][] = [
  ["Dashboard", "/dashboard", LayoutDashboard, "Risk forecasts, trend context and tracked accuracy at a glance"],
  ["Market Overview", "/market-overview", BarChart3, "Market stress and forecast risk across sectors"],
  ["Kenya", "/kenya", Landmark, "Kenyan markets hub: shilling rates, headlines and official sources"],
  ["Forecasts", "/forecasts", TrendingUp, "Next-5-day volatility forecast for every tracked stock"],
  ["Crypto", "/crypto", Coins, "Crypto volatility forecasts, tested direction models and news-event impact"],
  ["Watchlist", "/dashboard#watchlist", Star, "Your tracked stocks"],
  ["Portfolio", "/portfolio", Wallet, "A simulated portfolio sized by forecast risk"],
  ["Backtesting", "/backtesting", FlaskConical, "How risk-based position sizing performed historically"],
  ["News & Sentiment", "/news", Newspaper, "Headlines and sentiment from a connected news source"],
  ["Model Lab", "/model-lab", Cpu, "How the forecasting model works and how well it performs"],
  ["Settings", "/settings", Settings, "System status and data refresh"],
];

export default function Shell({ children, mode, asOf, tickers = [], onPick = () => {} }: {
  children: ReactNode; mode: string; asOf: string | null; tickers?: string[]; onPick?: (t: string) => void;
}) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const path = usePathname();
  const theme = useTheme();
  const toggle = () => {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.classList.toggle("dark", next === "dark");
    try { localStorage.setItem("theme", next); } catch {}
  };
  const cur = NAV.find((n) => n[1] === path) ?? NAV[0];
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-line bg-panel p-4 md:flex">
        <Link href="/" aria-label="QUANTORA home" className="mb-8 block px-1"><Logo descriptor /></Link>
        <nav aria-label="Main" className="space-y-1">
          {NAV.map(([n, href, Icon]) => {
            const active = path === href;
            return (
              <Link key={n} href={href} aria-current={active ? "page" : undefined} className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${active
                ? "bg-brand text-onbrand" : "text-fg2 hover:bg-fg/5"}`}>
                <Icon className={`h-[18px] w-[18px] ${active ? "text-onbrand" : "text-mute"}`} />{n}
              </Link>);
          })}
        </nav>
        <div className="mt-auto rounded-lg border border-line bg-bg p-3 text-[11px] leading-relaxed text-mute">
          Forecasts describe the <b className="text-fg2">size</b> of price swings, not direction. Educational only &mdash; not financial advice.
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="flex flex-wrap items-center gap-3 border-b border-line bg-panel px-4 py-3 md:px-6">
          <div className="flex w-full items-center justify-between md:hidden">
            <Link href="/" aria-label="QUANTORA home" className="flex items-center gap-2.5">
              <LogoMark className="h-8 w-8" /><span className="font-display text-base font-extrabold tracking-[0.16em]">QUANTORA</span>
            </Link>
            <button onClick={() => setOpen(!open)} aria-label="Menu" aria-expanded={open} className="grid h-9 w-9 place-items-center rounded-lg border border-line bg-panel">
              {open ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
          </div>
          {open && (
            <nav aria-label="Main (mobile)" className="w-full space-y-1 md:hidden">
              {NAV.map(([n, href, Icon]) => (
                <Link key={n} href={href} onClick={() => setOpen(false)} aria-current={path === href ? "page" : undefined} className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${path === href ? "bg-brand text-onbrand" : "text-fg2 hover:bg-fg/5"}`}>
                  <Icon className="h-[18px] w-[18px]" />{n}</Link>))}
            </nav>)}
          <div className="relative w-full sm:w-72">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-mute" />
            <input list="tk" value={q} onChange={(e) => setQ(e.target.value.toUpperCase())}
              onKeyDown={(e) => { if (e.key === "Enter" && q) { onPick(q); setQ(""); } }}
              placeholder="Search ticker, press Enter" aria-label="Search ticker"
              className="w-full rounded-lg border border-line bg-bg py-2 pl-9 pr-3 text-sm outline-none focus:border-brand" />
          </div>
          <datalist id="tk">{tickers.map((t) => <option key={t} value={t} />)}</datalist>
          <div className="ml-auto flex items-center gap-3 text-xs">
            {mode === "demo"
              ? <span className="rounded-full bg-warn/20 px-3 py-1 font-semibold text-warn">DEMO DATA - not real</span>
              : mode === "none"
              ? <span className="rounded-full bg-fg/10 px-3 py-1 font-medium text-fg2">No data available</span>
              : mode === ""
              ? <span className="flex items-center gap-1.5 rounded-full bg-warn/15 px-3 py-1 font-medium text-warn"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-warn" />Waiting for data...</span>
              : <span className="flex items-center gap-1.5 rounded-full bg-up/15 px-3 py-1 font-medium text-up"><span className="h-1.5 w-1.5 rounded-full bg-up" />Project data</span>}
            <span className="text-mute">{asOf ? `Prices through ${asOf} (end of day)` : ""}</span>
            <UserMenu />
            <button onClick={toggle} aria-label="Toggle light or dark theme"
              className="grid h-9 w-9 place-items-center rounded-lg border border-line bg-panel text-fg2 hover:bg-fg/5">
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>
        <main id="main" className="space-y-5 p-4 md:p-6">
          <div><h1 className="text-2xl font-extrabold">{cur[0]}</h1><p className="mt-0.5 text-sm text-mute">{cur[3]}</p></div>
          {children}
        </main>
        <footer className="px-6 pb-6 text-xs text-mute">Educational only - not financial advice. Prices from Yahoo Finance via yfinance (development use).</footer>
      </div>
    </div>
  );
}
