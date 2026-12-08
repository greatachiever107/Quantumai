"use client";
import { FormEvent, useEffect, useState } from "react";
import PasswordField from "@/components/auth/PasswordField";
import { Alert, inputCls, labelCls } from "@/components/auth/AuthShell";
import Button from "@/components/ui/Button";
import { passwordValid } from "@/lib/auth-validation";
import { authConfigured, supabaseBrowser } from "@/lib/supabase/client";

/** Profile management: display name and password. Hidden when auth isn't configured. */
export default function ProfileCard() {
  const [email, setEmail] = useState<string | null>(null);
  const [name, setName] = useState(""); const [pw, setPw] = useState(""); const [pw2, setPw2] = useState("");
  const [msg, setMsg] = useState<{ kind: "ok" | "error"; text: string } | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!authConfigured) return;
    supabaseBrowser().auth.getUser().then(({ data }) => { setEmail(data.user?.email ?? null); setName((data.user?.user_metadata?.full_name as string) ?? ""); });
  }, []);
  if (!authConfigured || !email) return null;

  async function save(e: FormEvent) {
    e.preventDefault(); setMsg(null);
    if (pw && !passwordValid(pw)) return setMsg({ kind: "error", text: "Your new password doesn't meet all the requirements." });
    if (pw && pw !== pw2) return setMsg({ kind: "error", text: "The passwords don't match." });
    setBusy(true);
    const { error } = await supabaseBrowser().auth.updateUser({ data: { full_name: name.trim() }, ...(pw ? { password: pw } : {}) });
    setBusy(false);
    if (error) return setMsg({ kind: "error", text: "We couldn't save your changes. If you changed your password, log in again and retry." });
    setPw(""); setPw2(""); setMsg({ kind: "ok", text: "Profile updated." });
  }
  return (
    <div className="card">
      <h2 className="text-base font-bold">Profile</h2>
      <p className="mt-1 text-sm text-mute">Signed in as <span className="text-fg">{email}</span></p>
      {msg && <div className="mt-4"><Alert kind={msg.kind}>{msg.text}</Alert></div>}
      <form onSubmit={save} className="mt-4 max-w-md space-y-4" noValidate>
        <div><label htmlFor="pname" className={labelCls}>Display name</label>
          <input id="pname" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" className={inputCls} /></div>
        <PasswordField id="newpw" label="New password (leave blank to keep current)" value={pw} onChange={setPw} autoComplete="new-password" showRules={pw.length > 0} />
        {pw && <PasswordField id="newpw2" label="Confirm new password" value={pw2} onChange={setPw2} autoComplete="new-password" />}
        <Button type="submit" disabled={busy}>{busy ? "Saving…" : "Save changes"}</Button>
      </form>
    </div>
  );
}
