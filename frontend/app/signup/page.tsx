"use client";
import { FormEvent, useState } from "react";
import Link from "next/link";
import AuthShell, { Alert, inputCls, labelCls } from "@/components/auth/AuthShell";
import PasswordField from "@/components/auth/PasswordField";
import Button from "@/components/ui/Button";
import { EMAIL_RE, passwordValid } from "@/lib/auth-validation";
import { authConfigured, supabaseBrowser } from "@/lib/supabase/client";

export default function SignupPage() {
  const [name, setName] = useState(""); const [email, setEmail] = useState("");
  const [pw, setPw] = useState(""); const [pw2, setPw2] = useState(""); const [agree, setAgree] = useState(false);
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [sent, setSent] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault(); setErr(null);
    if (!EMAIL_RE.test(email.trim())) return setErr("Enter a valid email address.");
    if (!passwordValid(pw)) return setErr("Your password doesn't meet all the requirements.");
    if (pw !== pw2) return setErr("The passwords don't match.");
    if (!agree) return setErr("Please confirm you understand QUANTORA provides educational analytics, not financial advice.");
    setBusy(true);
    const { error } = await supabaseBrowser().auth.signUp({ email: email.trim(), password: pw, options: {
      data: { full_name: name.trim() }, emailRedirectTo: `${window.location.origin}/auth/callback?next=/dashboard` } });
    setBusy(false);
    if (error) return setErr("We couldn't create your account. Check your details and try again.");
    setSent(true);
  }
  if (sent) return (
    <AuthShell title="Check your email" footer={<Link href="/login" className="font-semibold text-brand underline">Back to log in</Link>}>
      <Alert kind="ok">If this address can be registered, we&apos;ve sent a confirmation link to <strong>{email.trim()}</strong>. Open it to activate your account.</Alert>
      <p className="text-sm text-fg2">Open the link in the same browser you used to sign up. It can take a minute to arrive; check your spam folder too.</p>
    </AuthShell>);
  return (
    <AuthShell title="Create your account" subtitle="Free during the development preview."
      footer={<>Already registered? <Link href="/login" className="font-semibold text-brand underline">Log in</Link></>}>
      {!authConfigured && <Alert kind="info">Authentication isn&apos;t configured. Add NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY to frontend/.env.local.</Alert>}
      {err && <Alert kind="error">{err}</Alert>}
      <form onSubmit={submit} className="space-y-5" noValidate>
        <div><label htmlFor="name" className={labelCls}>Full name <span className="font-normal text-mute">(optional)</span></label>
          <input id="name" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" className={inputCls} /></div>
        <div><label htmlFor="email" className={labelCls}>Email</label>
          <input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required className={inputCls} /></div>
        <PasswordField id="password" label="Password" value={pw} onChange={setPw} autoComplete="new-password" showRules />
        <PasswordField id="confirm" label="Confirm password" value={pw2} onChange={setPw2} autoComplete="new-password" />
        <label className="flex items-start gap-2.5 text-sm text-fg2"><input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} className="mt-1 h-4 w-4 accent-[#183B35]" />
          <span>I understand QUANTORA provides educational analytics, not financial advice, and that forecasts can be wrong.</span></label>
        <Button type="submit" size="lg" className="w-full" disabled={busy || !authConfigured}>{busy ? "Creating account…" : "Create account"}</Button>
      </form>
    </AuthShell>
  );
}
