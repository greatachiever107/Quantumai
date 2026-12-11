"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { LogOut } from "lucide-react";
import { setCacheOwner } from "@/lib/api";
import { authConfigured, supabaseBrowser } from "@/lib/supabase/client";

/** Shows the signed-in email and a Sign out button. Renders nothing when auth isn't configured (local dev). */
export default function UserMenu() {
  const router = useRouter();
  const [email, setEmail] = useState<string | null>(null);
  useEffect(() => {
    if (!authConfigured) return;
    const sb = supabaseBrowser();
    sb.auth.getUser().then(({ data }) => { setEmail(data.user?.email ?? null); setCacheOwner(data.user?.id ?? null); });
    const { data: sub } = sb.auth.onAuthStateChange((_e, s) => { setEmail(s?.user?.email ?? null); setCacheOwner((s as { user?: { id?: string } } | null)?.user?.id ?? null); });
    return () => sub.subscription.unsubscribe();
  }, []);
  if (!authConfigured || !email) return null;
  const out = async () => { await supabaseBrowser().auth.signOut(); router.replace("/login"); router.refresh(); };
  return (
    <div className="flex items-center gap-2">
      <span className="hidden max-w-[180px] truncate text-xs text-mute lg:inline" title={email}>{email}</span>
      <button onClick={out} className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-line bg-panel px-3 text-xs font-semibold text-fg2 hover:bg-fg/5">
        <LogOut className="h-3.5 w-3.5" aria-hidden="true" />Sign out
      </button>
    </div>
  );
}
