"""Default-deny authentication and browser security middleware."""
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.responses import JSONResponse

from src.api.session_auth import COOKIE_NAME, verify_session


def _security_headers(response, *, private: bool = False):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if private:
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return response


async def require_authenticated_api(request: Request, call_next):
    """Require a signed session for management APIs and private files."""
    path = request.url.path
    protected_api = path.startswith("/api/")
    protected_files = path == "/static" or path.startswith("/static/")
    auth_endpoint = path.startswith("/auth/")
    private_response = protected_api or protected_files or auth_endpoint

    # Reject cross-origin state-changing requests, including login/logout.
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if origin:
            origin_host = urlsplit(origin).netloc.lower()
            request_host = request.headers.get("host", request.url.netloc).lower()
            if origin_host != request_host:
                return _security_headers(
                    JSONResponse(
                        status_code=403,
                        content={"detail": "跨站请求已拒绝"},
                    ),
                    private=True,
                )

    if protected_api or protected_files:
        if not verify_session(request.cookies.get(COOKIE_NAME)):
            return _security_headers(
                JSONResponse(status_code=401, content={"detail": "需要登录"}),
                private=True,
            )

    response = await call_next(request)
    return _security_headers(response, private=private_response)
