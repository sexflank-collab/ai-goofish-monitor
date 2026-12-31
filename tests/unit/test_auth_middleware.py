from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.auth_middleware import require_authenticated_api
from src.api.session_auth import COOKIE_NAME, create_session


def _client():
    app = FastAPI()
    app.middleware("http")(require_authenticated_api)

    @app.get("/api/private")
    async def private_api():
        return {"ok": True}

    @app.post("/api/private")
    async def mutate_private_api():
        return {"updated": True}

    @app.get("/static/private.png")
    async def private_static_placeholder():
        return {"private": True}

    return TestClient(app)


def test_management_api_rejects_missing_session():
    response = _client().get("/api/private")
    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"


def test_management_api_accepts_valid_session_and_disables_cache():
    client = _client()
    client.cookies.set(COOKIE_NAME, create_session("admin"))
    response = client.get("/api/private")
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_private_static_files_require_session():
    response = _client().get("/static/private.png")
    assert response.status_code == 401


def test_cross_origin_mutation_is_rejected_even_with_session():
    client = _client()
    client.cookies.set(COOKIE_NAME, create_session("admin"))
    response = client.post(
        "/api/private",
        headers={"Origin": "https://attacker.example"},
    )
    assert response.status_code == 403


def test_websocket_rejects_missing_session():
    from starlette.websockets import WebSocketDisconnect
    from src.api.routes import websocket

    app = FastAPI()
    app.include_router(websocket.router)
    client = TestClient(app)

    try:
        with client.websocket_connect("/ws"):
            raise AssertionError("unauthenticated websocket unexpectedly connected")
    except WebSocketDisconnect as exc:
        assert exc.code == 4401


def test_websocket_accepts_valid_session_and_same_origin():
    from src.api.routes import websocket

    app = FastAPI()
    app.include_router(websocket.router)
    client = TestClient(app)
    token = create_session("admin")

    with client.websocket_connect(
        "/ws",
        headers={"Origin": "http://testserver", "Cookie": f"{COOKIE_NAME}={token}"},
    ) as connection:
        assert connection is not None


def test_auth_mutations_reject_cross_origin_and_add_no_store_headers():
    client = _client()
    response = client.post(
        "/auth/logout",
        headers={"Origin": "https://attacker.example"},
    )
    assert response.status_code == 403
    assert response.headers["cache-control"] == "no-store"
