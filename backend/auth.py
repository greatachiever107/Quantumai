"""Supabase Auth verification for the QUANTORA API.

Tokens are verified by asking Supabase itself (GET /auth/v1/user), so no JWT secret is needed on this server and it works
with either legacy or asymmetric signing keys. Only SUPABASE_URL and the public SUPABASE_ANON_KEY are used. Never put the
service_role key here. Verified users are cached for 60 s to avoid one round trip per request (a signed-out token can
therefore stay valid for up to a minute).
"""
import hashlib
import logging
import os
import time

import httpx

log = logging.getLogger("quantora.auth")
TTL, MAX_CACHE = 60, 2000
_cache: dict[str, tuple[float, dict]] = {}


class AuthUnavailable(Exception):
    """Supabase could not be reached or answered unexpectedly. The API fails closed (503)."""


def supabase_url() -> str:
    return os.getenv("SUPABASE_URL", "").rstrip("/")


def anon_key() -> str:
    return os.getenv("SUPABASE_ANON_KEY", "")


def enabled() -> bool:
    """Auth is enforced only when both variables are set (otherwise ACCESS_KEY or open local use applies)."""
    return bool(supabase_url() and anon_key())


def public_paths() -> set[str]:
    """Optional opt-in list of endpoints readable without login, e.g. PUBLIC_ENDPOINTS=/api/v1/forecasts"""
    return {p.strip() for p in os.getenv("PUBLIC_ENDPOINTS", "").split(",") if p.strip()}


def bearer(header: str | None) -> str | None:
    if not header:
        return None
    scheme, _, token = header.strip().partition(" ")
    token = token.strip()
    return token if scheme.lower() == "bearer" and token else None


async def verify(token: str) -> dict | None:
    """Return {'id', 'email'} for a valid access token, None if rejected; raise AuthUnavailable on service trouble."""
    k, now = hashlib.sha256(token.encode()).hexdigest(), time.time()
    hit = _cache.get(k)
    if hit and hit[0] > now:
        return hit[1]
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(f"{supabase_url()}/auth/v1/user",
                            headers={"Authorization": f"Bearer {token}", "apikey": anon_key()})
    except httpx.HTTPError as e:
        log.warning("Supabase auth unreachable (%s)", type(e).__name__)
        raise AuthUnavailable from e
    if r.status_code in (401, 403):
        _cache.pop(k, None)
        return None
    if r.status_code != 200:
        log.warning("Supabase auth returned unexpected status %s", r.status_code)
        raise AuthUnavailable
    uid = r.json().get("id")
    if not uid:
        return None
    user = {"id": uid, "email": r.json().get("email")}
    if len(_cache) >= MAX_CACHE:
        _cache.clear()
    _cache[k] = (now + TTL, user)
    return user
