import Link from "next/link";
import type { AnchorHTMLAttributes, ButtonHTMLAttributes, ReactNode } from "react";

type Variant = "primary" | "secondary" | "ghost";
type Size = "sm" | "md" | "lg";
type Common = { variant?: Variant; size?: Size; className?: string; children: ReactNode };
type AsLink = Common & { href: string } & Omit<AnchorHTMLAttributes<HTMLAnchorElement>, keyof Common | "href">;
type AsButton = Common & { href?: undefined } & Omit<ButtonHTMLAttributes<HTMLButtonElement>, keyof Common>;

const BASE = "inline-flex items-center justify-center gap-2 rounded-lg font-semibold transition-colors disabled:pointer-events-none disabled:opacity-50";
const SIZE: Record<Size, string> = { sm: "px-3 py-1.5 text-xs", md: "px-4 py-2.5 text-sm", lg: "px-6 py-3.5 text-base" };
const VARIANT: Record<Variant, string> = {
  primary: "bg-brand text-onbrand hover:bg-brand/90",
  secondary: "border border-brand text-brand hover:bg-brand hover:text-onbrand",
  ghost: "text-fg2 hover:bg-fg/5",
};

/** One button for the whole product: renders a Next <Link> when `href` is given, otherwise a <button>. */
export default function Button(props: AsLink | AsButton) {
  const { variant = "primary", size = "md", className = "", children } = props;
  const cls = `${BASE} ${SIZE[size]} ${VARIANT[variant]} ${className}`;
  if (props.href !== undefined) {
    const { href, variant: _v, size: _s, className: _c, children: _ch, ...a } = props;
    return <Link href={href} className={cls} {...a}>{children}</Link>;
  }
  const { variant: _v, size: _s, className: _c, children: _ch, href: _h, ...b } = props;
  return <button className={cls} {...b}>{children}</button>;
}
