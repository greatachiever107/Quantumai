"use client";
import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import AuthShell, { Alert } from "@/components/auth/AuthShell";
import PasswordField from "@/components/auth/PasswordField";
import Button from "@/components/ui/Button";
import { passwordValid } from "@/lib/auth-validation";
import { authConfigured, supabaseBrowser } from "@/lib/supabase/client";

export default function ResetPasswordPage() {
  const router = useRouter();
  const [ready, setReady] = useState<"loading" | "yes" | "no">("loading");
  const [pw, setPw] = useState(""); const [pw2, setPw2] = useState("");
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { if (!authConfigured) return setReady("no"); supabaseBrowser().auth.getUser().then(({ data }) => setReady(data.user ? "yes" : "no")); }, []);
  async function submit(e: FormEvent) {
    e.preventDefault(); setErr(null);
    if (!passwordValid(pw)) return setErr("Your password doesn't meet all the requirements.");
    if (pw !== pw2) return setErr("The passwords don't match.");
    setBusy(true);
    const { error } = await supabaseBrowser().auth.updateUser({ password: pw });
    setBusy(false);
    if (error) return setErr("We couldn't update your password. Request a new reset link and try again.");
    router.replace("/dashboard"); router.refresh();
  }
  return (
    <AuthShell title="Choose a new password">
      {ready === "loading" && <p className="text-sm text-mute" role="status">Checking your reset link…</p>}
      {ready === "no" && <Alert kind="error">This reset link is invalid or has expired. <Link href="/forgot-password" className="font-semibold underline">Request a new one</Link>.</Alert>}
      {ready === "yes" && (<>
        {err && <Alert kind="error">{err}</Alert>}
        <form onSubmit={submit} className="space-y-5" noValidate>
          <PasswordField id="password" label="New password" value={pw} onChange={setPw} autoComplete="new-password" showRules />
          <PasswordField id="confirm" label="Confirm new password" value={pw2} onChange={setPw2} autoComplete="new-password" />
          <Button type="submit" size="lg" className="w-full" disabled={busy}>{busy ? "Saving…" : "Update password"}</Button>
        </form></>)}
    </AuthShell>
  );
}
