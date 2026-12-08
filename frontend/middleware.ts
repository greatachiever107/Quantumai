import { NextResponse, type NextRequest } from "next/server";
import { createServerClient, type CookieOptions } from "@supabase/ssr";

const PROTECTED = ["/dashboard", "/forecasts", "/crypto", "/kenya", "/market-overview", "/backtesting", "/portfolio", "/model-lab", "/news", "/settings"];
const AUTH_PAGES = ["/login", "/signup", "/forgot-password"];
const hit = (p: string, list: string[]) => list.some((x) => p === x || p.startsWith(`${x}/`));

function go(req: NextRequest, to: string, next?: string) {
  const u = req.nextUrl.clone(); u.pathname = to; u.search = "";
  if (next) u.searchParams.set("next", next);
  return NextResponse.redirect(u);
}

export async function middleware(req: NextRequest) {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL, key = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  const path = req.nextUrl.pathname;
  let res = NextResponse.next({ request: req });
  if (!url || !key) {
    // Not configured: open in local development, but fail closed in production.
    return hit(path, PROTECTED) && process.env.NODE_ENV === "production" ? go(req, "/login") : res;
  }
  const supabase = createServerClient(url, key, { cookies: {
    getAll: () => req.cookies.getAll(),
    setAll: (list: { name: string; value: string; options: CookieOptions }[]) => {
      list.forEach(({ name, value }) => req.cookies.set(name, value));
      res = NextResponse.next({ request: req });
      list.forEach(({ name, value, options }) => res.cookies.set(name, value, options));
    },
  } });
  const { data: { user } } = await supabase.auth.getUser(); // verifies the token with Supabase, not just the cookie
  if (!user && hit(path, PROTECTED)) return go(req, "/login", path);
  if (user && hit(path, AUTH_PAGES)) return go(req, "/dashboard");
  return res;
}

export const config = { matcher: ["/((?!_next/static|_next/image|icon.svg|favicon.ico).*)"] };
