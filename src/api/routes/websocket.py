"""
WebSocket 路由
提供经过会话认证的实时通信功能
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Set
from urllib.parse import urlsplit
from src.api.session_auth import COOKIE_NAME, verify_session

router = APIRouter()
active_connections: Set[WebSocket] = set()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """仅允许持有有效会话且同源发起的浏览器连接。"""
    username = verify_session(websocket.cookies.get(COOKIE_NAME))
    origin = websocket.headers.get("origin")
    host = websocket.headers.get("host", "")
    if not username or not origin or urlsplit(origin).netloc.lower() != host.lower():
        await websocket.close(code=4401)
        return

    await websocket.accept()
    active_connections.add(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        print(f"WebSocket 错误: {exc}")
    finally:
        active_connections.discard(websocket)


async def broadcast_message(message_type: str, data: dict):
    """向所有已认证连接广播消息。"""
    message = {"type": message_type, "data": data}
    disconnected = set()
    for connection in active_connections:
        try:
            await connection.send_json(message)
        except Exception:
            disconnected.add(connection)
    for connection in disconnected:
        active_connections.discard(connection)
