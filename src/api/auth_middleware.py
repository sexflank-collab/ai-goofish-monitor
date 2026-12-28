"""Default-deny authentication middleware for management APIs and private files."""
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.responses import JSONResponse

from src.api.session_auth import COOKIE_NAME, verify_session


async def require_authenticated_api(request: Request, call_next):
    """Require a signed session for all management APIs and private static files."""
    path = request.url.path
    protected_api = path.startswith("/api/")
    protected_files = path == "/static" or path.startswith("/static/")

    if protected_api or protected_files:
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if origin and urlsplit(origin).netloc.lower() != request.url.netloc.lower():
                return JSONResponse(
                    status_code=403,
                    content={"detail": "跨站请求已拒绝"},
                    headers={"Cache-Control": "no-store"},
                )

        if not verify_session(request.cookies.get(COOKIE_NAME)):
            return JSONResponse(
                status_code=401,
                content={"detail": "需要登录"},
                headers={"Cache-Control": "no-store"},
            )

    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    if protected_api or protected_files:
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return response
