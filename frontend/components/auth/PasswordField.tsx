"use client";
import { useState } from "react";
import { Check, Eye, EyeOff } from "lucide-react";
import { PASSWORD_RULES } from "@/lib/auth-validation";
import { inputCls, labelCls } from "@/components/auth/AuthShell";

export default function PasswordField({ id, label, value, onChange, autoComplete, showRules = false }: {
  id: string; label: string; value: string; onChange: (v: string) => void; autoComplete: string; showRules?: boolean;
}) {
  const [show, setShow] = useState(false);
  return (
    <div>
      <label htmlFor={id} className={labelCls}>{label}</label>
      <div className="relative">
        <input id={id} type={show ? "text" : "password"} value={value} onChange={(e) => onChange(e.target.value)}
          autoComplete={autoComplete} required className={`${inputCls} pr-11`} />
        <button type="button" onClick={() => setShow(!show)} aria-label={show ? "Hide password" : "Show password"} aria-pressed={show}
          className="absolute right-1.5 top-1/2 grid h-8 w-8 -translate-y-1/2 place-items-center rounded-md text-mute hover:text-fg">
          {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
        </button>
      </div>
      {showRules && (
        <ul className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 text-xs" aria-label="Password requirements">
          {PASSWORD_RULES.map(([t, ok]) => (
            <li key={t} className={`flex items-center gap-1.5 ${ok(value) ? "text-up" : "text-mute"}`}>
              <Check className={`h-3 w-3 ${ok(value) ? "opacity-100" : "opacity-30"}`} aria-hidden="true" />{t}
            </li>))}
        </ul>)}
    </div>
  );
}
