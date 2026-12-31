"""Signed, HttpOnly browser sessions for the single-admin web console."""
import base64
import hashlib
import hmac
import os
import secrets
import time
from dotenv import dotenv_values
from typing import Optional

COOKIE_NAME = "monitor_session"
SESSION_TTL_SECONDS = 12 * 60 * 60
# A process-local fallback keeps development usable, but logs everyone out on restart.
# Production deployments should set WEB_SESSION_SECRET to a persistent random value.
_ENV_FILE_SECRET = dotenv_values(".env").get("WEB_SESSION_SECRET")
_SECRET = (os.getenv("WEB_SESSION_SECRET") or _ENV_FILE_SECRET or secrets.token_urlsafe(48)).encode("utf-8")


def create_session(username: str, now: Optional[int] = None) -> str:
    expires = (int(time.time()) if now is None else now) + SESSION_TTL_SECONDS
    payload = f"{username}\n{expires}".encode("utf-8")
    encoded = base64.urlsafe_b64encode(payload).rstrip(b"=").decode("ascii")
    signature = hmac.new(_SECRET, encoded.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{encoded}.{signature}"


def verify_session(token: Optional[str], now: Optional[int] = None) -> Optional[str]:
    if not token or "." not in token:
        return None
    encoded, supplied_signature = token.rsplit(".", 1)
    expected = hmac.new(_SECRET, encoded.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(supplied_signature, expected):
        return None
    try:
        padded = encoded + "=" * (-len(encoded) % 4)
        username, expires_text = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8").split("\n", 1)
        expires = int(expires_text)
    except (ValueError, UnicodeDecodeError):
        return None
    current = int(time.time()) if now is None else now
    if not username or expires <= current or expires > current + SESSION_TTL_SECONDS + 60:
        return None
    return username
