/** QUANTORA mark and wordmark. Colours follow the theme tokens (forest on ivory, mint on deep forest). */
export function LogoMark({ className = "h-9 w-9", inverse = false }: { className?: string; inverse?: boolean }) {
  return (
    <svg viewBox="0 0 32 32" className={className} fill="none" aria-hidden="true">
      <rect width="32" height="32" rx="8" className={inverse ? "fill-mint" : "fill-brand"} />
      <circle cx="15.5" cy="15" r="7" className={inverse ? "stroke-forest" : "stroke-onbrand"} strokeWidth="2.4" />
      <path d="M18.5 18.5 L24 24" className={inverse ? "stroke-forest" : "stroke-onbrand"} strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  );
}

export default function Logo({ descriptor = false, inverse = false, className = "" }: { descriptor?: boolean; inverse?: boolean; className?: string }) {
  return (
    <div className={`flex items-center gap-3 ${className}`}>
      <LogoMark inverse={inverse} />
      <div className="leading-none">
        <div className={`font-display text-[17px] font-extrabold tracking-[0.16em] ${inverse ? "text-ivory" : "text-fg"}`}>QUANTORA</div>
        {descriptor && (
          <div className={`mt-1.5 text-[8.5px] font-semibold uppercase leading-[1.35] tracking-[0.12em] ${inverse ? "text-ivory/70" : "text-mute"}`}>
            Quantitative Finance<br />&amp; AI Technology
          </div>
        )}
      </div>
    </div>
  );
}
