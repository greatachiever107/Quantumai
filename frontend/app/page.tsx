import type { Metadata } from "next";
import Link from "next/link";
import { Coins, Cpu, FlaskConical, Gauge, Landmark, Radar, ShieldCheck, Sparkles } from "lucide-react";
import Logo from "@/components/Logo";
import Button from "@/components/ui/Button";
import ForecastPreview from "@/components/marketing/ForecastPreview";
import { LOGIN_HREF, SIGNUP_HREF } from "@/lib/routes";

export const metadata: Metadata = {
  title: { absolute: "QUANTORA | Quantitative Finance & AI Technology" },
  description: "Analyze markets, forecast volatility and understand financial risk with machine-learning models that publish their own track record.",
  openGraph: { title: "QUANTORA | Intelligence Beyond the Market", description: "Quantitative finance meets machine learning: volatility forecasts, risk analytics and backtesting.", type: "website" },
};

const NAV = [["Home", "#top"], ["Solutions", "#solutions"], ["Markets", "#markets"], ["Research", "#research"], ["About", "#about"]] as const;

const CAPS = [
  [Sparkles, "AI-Powered Market Intelligence", "Machine-learning models and rule-based news tagging turn market data into risk context. No price targets and no buy or sell calls."],
  [Gauge, "Volatility Forecasting", "Five-day forecasts from an ensemble of EWMA, ridge and gradient-boosting models, scored against a naive baseline."],
  [ShieldCheck, "Quantitative Risk Analytics", "See whether expected risk is calm or elevated against each asset's own history, with ranges instead of false precision."],
  [Radar, "Algorithmic Research", "Event studies on earnings, FOMC and jobs reports show when markets genuinely move more, and when they don't."],
  [FlaskConical, "Financial Backtesting", "Walk-forward validation and position-sizing backtests, including the results that don't flatter the model."],
  [Coins, "Cryptocurrency Intelligence", "Volatility forecasts with 80% ranges for ten major coins. Direction is shown only if a model passes validation."],
  [Landmark, "Kenyan Economic Indicators", "Central Bank Rate, inflation and shilling exchange rates from official sources, with freshness warnings."],
  [Cpu, "Financial Data Science", "A reproducible pipeline with automated data checks before every publish and a public track record."],
] as const;

const FINDINGS = [
  ["−16%", "Forecast error vs a naive baseline", "In walk-forward testing the ensemble's mean absolute error was about 16% lower. Live tracking is still young: 63 forecasts over 6 weeks, closer than naive 54% of the time."],
  ["3.05×", "Typical move on earnings day", "Across 400 earnings events, stocks moved about three times a normal day. FOMC days showed about 1.2×, and jobs reports showed no significant effect on single stocks."],
  ["0 of 12", "Crypto direction models validated", "None beat chance under strict testing, so QUANTORA shows crypto volatility, not direction. We publish negative results."],
] as const;

export default function Home() {
  return (
    <div id="top">
      <header className="sticky top-0 z-40 border-b border-line bg-bg/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3.5">
          <Link href="/" aria-label="QUANTORA home"><Logo /></Link>
          <nav aria-label="Main" className="hidden items-center gap-7 text-sm font-medium text-fg2 md:flex">
            {NAV.map(([n, h]) => <a key={n} href={h} className="hover:text-fg">{n}</a>)}
          </nav>
          <div className="hidden items-center gap-2 md:flex">
            <Button href={LOGIN_HREF} variant="ghost">Log in</Button><Button href={SIGNUP_HREF}>Get Started</Button>
          </div>
          <details className="relative md:hidden">
            <summary className="cursor-pointer list-none rounded-lg border border-line bg-panel px-3 py-2 text-sm font-semibold">Menu</summary>
            <div className="absolute right-0 mt-2 w-56 space-y-1 rounded-xl border border-line bg-panel p-2 shadow-lg">
              {NAV.map(([n, h]) => <a key={n} href={h} className="block rounded-lg px-3 py-2 text-sm hover:bg-fg/5">{n}</a>)}
              <Button href={LOGIN_HREF} variant="secondary" className="w-full">Log in</Button><Button href={SIGNUP_HREF} className="w-full">Get Started</Button>
            </div>
          </details>
        </div>
      </header>

      <main id="main">
        <section className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-20 pt-16 md:grid-cols-[1.1fr_1fr] md:pt-24">
          <div>
            <p className="reveal text-xs font-semibold uppercase tracking-[0.2em] text-mute">Quantitative Finance &amp; AI Technology</p>
            <h1 className="reveal reveal-2 mt-5 text-5xl font-extrabold leading-[1.05] md:text-6xl">Intelligence Beyond the Market.</h1>
            <p className="reveal reveal-3 mt-6 max-w-xl text-lg leading-relaxed text-fg2">Where quantitative finance meets artificial intelligence. Discover smarter ways to analyze markets, forecast volatility and understand financial risk.</p>
            <div className="reveal reveal-3 mt-9 flex flex-wrap gap-3"><Button href={SIGNUP_HREF} size="lg">Get Started</Button><Button href="#solutions" variant="secondary" size="lg">Explore Platform</Button></div>
          </div>
          <figure className="reveal reveal-3" aria-label="Illustration of a volatility forecast range">
            <svg viewBox="0 0 480 320" className="w-full rounded-xl border border-line bg-panel" role="img" aria-label="Illustration: a widening range of possible outcomes around a central path">
              <g className="stroke-line" strokeWidth="1">{[60, 120, 180, 240].map((y) => <line key={y} x1="24" x2="456" y1={y} y2={y} />)}</g>
              <path d="M24 170 C140 165 200 150 300 120 L456 40 L456 280 L300 215 C200 185 140 178 24 170Z" className="fill-brand/10" />
              <path d="M24 170 C140 165 200 150 300 120 L456 70" className="stroke-brand/40" fill="none" strokeWidth="1.5" />
              <path d="M24 170 C140 175 200 190 300 215 L456 255" className="stroke-brand/40" fill="none" strokeWidth="1.5" />
              <path d="M24 170 C140 170 200 170 300 168 L456 162" className="stroke-brand" fill="none" strokeWidth="2.5" strokeLinecap="round" />
              <circle cx="24" cy="170" r="4" className="fill-brand" />
            </svg>
            <figcaption className="mt-2 text-xs text-mute">Illustration only, not market data. Volatility forecasts describe the size of expected moves, not their direction.</figcaption>
          </figure>
        </section>

        <section id="solutions" className="border-y border-line bg-panel py-20">
          <div className="mx-auto max-w-6xl px-5">
            <h2 className="text-3xl font-extrabold md:text-4xl">One platform, eight capabilities</h2>
            <p className="mt-3 max-w-2xl text-fg2">Built on classical machine learning and statistics, tested out-of-sample, and honest about what the evidence supports.</p>
            <div className="mt-10 grid gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-2 lg:grid-cols-4">
              {CAPS.map(([Icon, t, d]) => (
                <div key={t} className="bg-panel p-6"><Icon className="h-5 w-5 text-brand" aria-hidden="true" /><h3 className="mt-4 text-base font-bold">{t}</h3><p className="mt-2 text-sm leading-relaxed text-fg2">{d}</p></div>
              ))}
            </div>
          </div>
        </section>

        <section id="markets" className="mx-auto max-w-6xl px-5 py-20">
          <h2 className="text-3xl font-extrabold md:text-4xl">See the platform, with real output</h2>
          <p className="mt-3 mb-8 max-w-2xl text-fg2">This preview reads live from the QUANTORA forecast service. If the service is offline or in demo mode, it says so instead of showing placeholder numbers.</p>
          <ForecastPreview />
        </section>

        <section id="research" className="border-y border-line bg-panel py-20">
          <div className="mx-auto max-w-6xl px-5">
            <h2 className="text-3xl font-extrabold md:text-4xl">Research and insights</h2>
            <p className="mt-3 max-w-2xl text-fg2">What our own testing found, including the findings that cut against the hype. Results from the project snapshot of 30 November 2026.</p>
            <div className="mt-10 grid gap-6 md:grid-cols-3">
              {FINDINGS.map(([n, t, d]) => (
                <article key={t} className="rounded-xl border border-line bg-bg p-6"><div className="fig text-4xl font-semibold text-brand">{n}</div><h3 className="mt-3 text-base font-bold">{t}</h3><p className="mt-2 text-sm leading-relaxed text-fg2">{d}</p></article>
              ))}
            </div>
          </div>
        </section>

        <section id="about" className="mx-auto max-w-6xl px-5 py-20">
          <div className="grid gap-10 md:grid-cols-2">
            <div><h2 className="text-3xl font-extrabold md:text-4xl">About QUANTORA</h2>
              <p className="mt-4 leading-relaxed text-fg2">QUANTORA is a quantitative finance and AI technology platform. It combines mathematical modelling, machine learning and financial data analytics to help people understand risk. Every model is scored against a simple baseline, and the results are published whether or not they are flattering.</p></div>
            <div className="rounded-xl bg-forest p-8 text-ivory"><h2 className="text-2xl font-extrabold text-ivory">Start with the evidence.</h2>
              <p className="mt-3 text-sm leading-relaxed text-ivory/80">Explore forecasts, backtests and the model track record in the dashboard.</p>
              <Link href={SIGNUP_HREF} className="mt-6 inline-flex rounded-lg bg-mint px-5 py-3 text-sm font-semibold text-forest hover:bg-mint/90">Get Started</Link></div>
          </div>
        </section>
      </main>

      <footer className="border-t border-line bg-panel">
        <div className="mx-auto grid max-w-6xl gap-10 px-5 py-12 md:grid-cols-[1.4fr_1fr_1fr]">
          <div><Logo descriptor /><p className="mt-4 max-w-sm text-xs leading-relaxed text-mute">QUANTORA provides educational analytics, not investment advice. Forecasts describe the expected size of price movements, not their direction, and can be wrong. Past performance does not guarantee future results. Market data shown is end-of-day and may be delayed or incomplete. Consult a licensed adviser before making financial decisions.</p></div>
          <nav aria-label="Platform" className="text-sm"><div className="mb-3 text-xs font-semibold uppercase tracking-wider text-mute">Platform</div>
            <ul className="space-y-2 text-fg2">{[["Dashboard", "/dashboard"], ["Forecasts", "/forecasts"], ["Crypto", "/crypto"], ["Kenya", "/kenya"], ["Backtesting", "/backtesting"]].map(([n, h]) => <li key={n}><Link href={h} className="hover:text-fg">{n}</Link></li>)}</ul></nav>
          <nav aria-label="Company" className="text-sm"><div className="mb-3 text-xs font-semibold uppercase tracking-wider text-mute">Company</div>
            <ul className="space-y-2 text-fg2">{NAV.slice(1).map(([n, h]) => <li key={n}><a href={h} className="hover:text-fg">{n}</a></li>)}</ul></nav>
        </div>
        <div className="border-t border-line py-5 text-center text-xs text-mute">© 2026 QUANTORA. All rights reserved.</div>
      </footer>
    </div>
  );
}
