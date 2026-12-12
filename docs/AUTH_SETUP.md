# QUANTORA authentication (Phase 4a: frontend)

Provider: Supabase Auth (email + password, email verification). Sessions live in secure cookies via `@supabase/ssr`.

## Supabase dashboard settings
- Authentication -> URL Configuration: Site URL `http://localhost:3000`; Redirect URLs `http://localhost:3000/auth/callback`
  (add your Vercel URL and `/auth/callback` for production).
- Authentication -> Providers -> Email: enabled, "Confirm email" ON.
- The built-in mailer has a very low hourly email limit. Configure custom SMTP before real users sign up.

## How it works
- `middleware.ts` verifies the user with Supabase on every request. Signed-out visitors to `/dashboard` and the analytics
  pages are sent to `/login?next=...`. Signed-in users are bounced away from `/login` and `/signup`.
  If the Supabase variables are missing, local development stays open and production fails closed (redirects to login).
- `/auth/callback` exchanges the emailed one-time code for a session (verification and password reset links).
- `next` redirects are restricted to same-site paths (`lib/auth-validation.ts`).

## Phase 4b: backend (API) protection
- Set `SUPABASE_URL` and `SUPABASE_ANON_KEY` (public key only) in the API's environment. The API then requires a signed-in user's
  Bearer token on every `/api/v1` call except `/health`, verifying it with Supabase (`backend/auth.py`, cached 60 s).
  The legacy `ACCESS_KEY` applies only when those two variables are not set. With neither set the API is open (local use only).
- If Supabase is unreachable the API answers 503 (fails closed). Bad or missing tokens get 401.
- `PUBLIC_ENDPOINTS` (comma-separated paths, default empty) is an explicit opt-in for endpoints readable without login.
  Leave it empty until market-data licensing is settled.
- Per-user watchlist: run `docs/supabase_watchlist.sql` once in the Supabase SQL editor. The API reads/writes the table as the
  signed-in user, so row-level security restricts each person to their own row. The news universe still uses the shared list.
- Tokens are verified by Supabase on each (uncached) request; no JWT secret is stored on the API server.
- Known limits: a signed-out token can remain valid for up to 60 s (cache); the homepage preview shows a "sign in" message for
  visitors because forecasts are private.

## Phase 6: hardening
- `/api/v1/health` is public and minimal (`status`, `mode`, `crypto_data`). Detailed status moved to `/api/v1/status` (login required;
  never includes server paths). This is a documented contract change; the Settings page uses `/status`.
- `/docs` and `/openapi.json` are off whenever Supabase auth or `ACCESS_KEY` is configured (set `ENABLE_DOCS=1` to override).
- `/api/v1/fx/kes/raw` (debug) returns 404 unless `ENABLE_DEBUG_ENDPOINTS=1`.
- Per-IP rate limit: `RATE_LIMIT_PER_MIN` (default 240, `0` disables). In-memory and best-effort (the client IP comes from
  `X-Forwarded-For`, which a determined client can spoof); the login requirement is the real protection.
- Failures (5xx) and calls slower than 2 s are logged with method, path, status and time only: never tokens or query strings.
- Responses carry `X-Content-Type-Options`, `Referrer-Policy` and `Cache-Control: no-store`. The website sends `X-Frame-Options: DENY`,
  `Referrer-Policy`, `X-Content-Type-Options` and `Permissions-Policy` (see `frontend/next.config.js`).
- Not yet done: a Content-Security-Policy for the website (needs careful testing with the inline theme script and fonts).
