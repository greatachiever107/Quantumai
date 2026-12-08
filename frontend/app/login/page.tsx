"use client";
import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import AuthShell, { Alert, inputCls, labelCls } from "@/components/auth/AuthShell";
import PasswordField from "@/components/auth/PasswordField";
import Button from "@/components/ui/Button";
import { EMAIL_RE, safeNext } from "@/lib/auth-validation";
import { authConfigured, supabaseBrowser } from "@/lib/supabase/client";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState(""); const [password, setPassword] = useState("");
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => {
    const e = new URLSearchParams(window.location.search).get("error");
    if (e === "link") setErr("That email link is invalid, expired or was opened in a different browser. Log in, or request a new link.");
    if (e === "session") setErr("The data service did not accept your session, so you were signed out. Log in again. If this keeps happening, the API's Supabase settings may not match this site's.");
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault(); setErr(null);
    if (!EMAIL_RE.test(email.trim())) return setErr("Enter a valid email address.");
    setBusy(true);
    const { error } = await supabaseBrowser().auth.signInWithPassword({ email: email.trim(), password });
    if (error) {
      setBusy(false);
      return setErr(/confirm/i.test(error.message) ? "Please verify your email first. Check your inbox for the confirmation link." : "Invalid email or password.");
    }
    router.replace(safeNext(new URLSearchParams(window.location.search).get("next"))); router.refresh();
  }
  return (
    <AuthShell title="Log in" subtitle="Welcome back to QUANTORA."
      footer={<>New here? <Link href="/signup" className="font-semibold text-brand underline">Create an account</Link></>}>
      {!authConfigured && <Alert kind="info">Authentication isn&apos;t configured. Add NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY to frontend/.env.local.</Alert>}
      {err && <Alert kind="error">{err}</Alert>}
      <form onSubmit={submit} className="space-y-5" noValidate>
        <div><label htmlFor="email" className={labelCls}>Email</label>
          <input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required className={inputCls} /></div>
        <PasswordField id="password" label="Password" value={password} onChange={setPassword} autoComplete="current-password" />
        <div className="text-right text-sm"><Link href="/forgot-password" className="text-fg2 underline hover:text-fg">Forgot password?</Link></div>
        <Button type="submit" size="lg" className="w-full" disabled={busy || !authConfigured}>{busy ? "Signing in…" : "Log in"}</Button>
      </form>
    </AuthShell>
  );
}
