"use client";
import { FormEvent, useState } from "react";
import Link from "next/link";
import AuthShell, { Alert, inputCls, labelCls } from "@/components/auth/AuthShell";
import Button from "@/components/ui/Button";
import { EMAIL_RE } from "@/lib/auth-validation";
import { authConfigured, supabaseBrowser } from "@/lib/supabase/client";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState(""); const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false); const [done, setDone] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault(); setErr(null);
    if (!EMAIL_RE.test(email.trim())) return setErr("Enter a valid email address.");
    setBusy(true);
    await supabaseBrowser().auth.resetPasswordForEmail(email.trim(), { redirectTo: `${window.location.origin}/auth/callback?next=/reset-password` });
    setBusy(false); setDone(true); // same message whether or not the account exists
  }
  return (
    <AuthShell title="Reset your password" subtitle="We'll email you a link to choose a new one." footer={<Link href="/login" className="font-semibold text-brand underline">Back to log in</Link>}>
      {!authConfigured && <Alert kind="info">Authentication isn&apos;t configured. Add the Supabase keys to frontend/.env.local.</Alert>}
      {err && <Alert kind="error">{err}</Alert>}
      {done ? <Alert kind="ok">If an account exists for that address, a reset link is on its way. Open it in this browser.</Alert> : (
        <form onSubmit={submit} className="space-y-5" noValidate>
          <div><label htmlFor="email" className={labelCls}>Email</label>
            <input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required className={inputCls} /></div>
          <Button type="submit" size="lg" className="w-full" disabled={busy || !authConfigured}>{busy ? "Sending…" : "Send reset link"}</Button>
        </form>)}
    </AuthShell>
  );
}
