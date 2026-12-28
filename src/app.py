"""
新架构的主应用入口
整合所有路由和服务
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from src.api.routes import (
    dashboard,
    tasks,
    logs,
    settings,
    prompts,
    results,
    login_state,
    websocket,
    accounts,
)
from src.api.dependencies import (
    set_process_service,
    set_scheduler_service,
    set_task_generation_service,
)
from src.services.task_service import TaskService
from src.services.process_service import ProcessService
from src.services.scheduler_service import SchedulerService
from src.services.task_log_cleanup_service import cleanup_task_logs
from src.services.task_generation_service import TaskGenerationService
from src.infrastructure.persistence.sqlite_bootstrap import bootstrap_sqlite_storage
from src.infrastructure.persistence.sqlite_task_repository import SqliteTaskRepository
from src.infrastructure.config.settings import settings as app_settings


# 全局服务实例
process_service = ProcessService()
scheduler_service = SchedulerService(process_service)
task_generation_service = TaskGenerationService()


async def _sync_task_runtime_status(task_id: int, is_running: bool) -> None:
    task_service = TaskService(SqliteTaskRepository())
    task = await task_service.get_task(task_id)
    if not task or task.is_running == is_running:
        return
    await task_service.update_task_status(task_id, is_running)
    await websocket.broadcast_message(
        "task_status_changed",
        {"id": task_id, "is_running": is_running},
    )


process_service.set_lifecycle_hooks(
    on_started=lambda task_id: _sync_task_runtime_status(task_id, True),
    on_stopped=lambda task_id: _sync_task_runtime_status(task_id, False),
)

# 设置全局 ProcessService 实例供依赖注入使用
set_process_service(process_service)
set_scheduler_service(scheduler_service)
set_task_generation_service(task_generation_service)


@asynccontextmanager
def validate_security_configuration() -> None:
    """拒绝已知弱口令或缺失的会话签名密钥，避免不安全地启动管理服务。"""
    session_secret = os.getenv("WEB_SESSION_SECRET") or dotenv_values(".env").get("WEB_SESSION_SECRET") or ""
    if len(app_settings.web_password or "") < 12:
        raise RuntimeError("安全配置缺失：请在 .env 中设置至少 12 位的 WEB_PASSWORD。")
    if app_settings.web_password == "admin123":
        raise RuntimeError("安全配置不安全：请先修改默认 WEB_PASSWORD。")
    if len(session_secret) < 32:
        raise RuntimeError("安全配置缺失：请设置至少 32 位随机字符串作为 WEB_SESSION_SECRET。")


async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    validate_security_configuration()
    print("正在启动应用...")
    bootstrap_sqlite_storage()
    cleanup_task_logs(keep_days=app_settings.task_log_retention_days)

    # 重置所有任务状态为停止
    task_repo = SqliteTaskRepository()
    task_service = TaskService(task_repo)
    tasks_list = await task_service.get_all_tasks()

    for task in tasks_list:
        if task.is_running:
            await task_service.update_task_status(task.id, False)

    # 加载定时任务
    await scheduler_service.reload_jobs(tasks_list)
    scheduler_service.start()

    print("应用启动完成")

    yield

    # 关闭时
    print("正在关闭应用...")
    scheduler_service.stop()
    await process_service.stop_all()
    print("应用已关闭")


# 创建 FastAPI 应用
app = FastAPI(
    title="闲鱼智能监控机器人",
    description="基于AI的闲鱼商品监控系统",
    version="2.0.0",
    lifespan=lifespan
)

# 注册路由
app.include_router(tasks.router)
app.include_router(dashboard.router)
app.include_router(logs.router)
app.include_router(settings.router)
app.include_router(prompts.router)
app.include_router(results.router)
app.include_router(login_state.router)
app.include_router(websocket.router)
app.include_router(accounts.router)

# 挂载静态文件
# 旧的静态文件目录（用于截图等）
app.mount("/static", StaticFiles(directory="static"), name="static")

# 挂载 Vue 3 前端构建产物
# 注意：需要在所有 API 路由之后挂载，以避免覆盖 API 路由
import os
if os.path.exists("dist"):
    app.mount("/assets", StaticFiles(directory="dist/assets"), name="assets")


# 健康检查端点
@app.get("/health")
async def health_check():
    """健康检查（无需认证）"""
    return {"status": "healthy", "message": "服务正常运行"}


# 认证状态检查端点
from fastapi import Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from src.api.session_auth import COOKIE_NAME, SESSION_TTL_SECONDS, create_session, verify_session
import hmac
import time
from urllib.parse import urlsplit
from dotenv import dotenv_values

class LoginRequest(BaseModel):
    username: str
    password: str


_login_failures: dict[str, list[float]] = {}


@app.post("/auth/status")
async def auth_status(payload: LoginRequest, request: Request):
    """验证管理员凭据并签发 HttpOnly 会话 Cookie。"""
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    recent_failures = [stamp for stamp in _login_failures.get(client_ip, []) if now - stamp < 300]
    if len(recent_failures) >= 10:
        raise HTTPException(status_code=429, detail="登录尝试过于频繁，请稍后再试")

    username_ok = hmac.compare_digest(payload.username.encode("utf-8"), app_settings.web_username.encode("utf-8"))
    password_ok = hmac.compare_digest(payload.password.encode("utf-8"), app_settings.web_password.encode("utf-8"))
    if not (username_ok and password_ok):
        recent_failures.append(now)
        _login_failures[client_ip] = recent_failures
        raise HTTPException(status_code=401, detail="认证失败")
    _login_failures.pop(client_ip, None)

    response = JSONResponse({"authenticated": True, "username": payload.username})
    response.set_cookie(
        key=COOKIE_NAME,
        value=create_session(payload.username),
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=(request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https"),
        samesite="strict",
        path="/",
    )
    return response


@app.get("/auth/session")
async def auth_session(request: Request):
    """检查当前浏览器会话是否仍有效。"""
    username = verify_session(request.cookies.get(COOKIE_NAME))
    if not username:
        raise HTTPException(status_code=401, detail="登录已过期")
    return {"authenticated": True, "username": username}


@app.post("/auth/logout")
async def auth_logout():
    response = JSONResponse({"authenticated": False})
    response.delete_cookie(key=COOKIE_NAME, path="/", httponly=True, samesite="strict")
    return response


@app.middleware("http")
async def require_authenticated_api(request: Request, call_next):
    """所有管理 API 默认要求有效的服务端会话；健康检查和登录入口除外。"""
    path = request.url.path
    protected_api = path.startswith("/api/")
    protected_files = path == "/static" or path.startswith("/static/")
    if (protected_api or protected_files):
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if origin and urlsplit(origin).netloc.lower() != request.url.netloc.lower():
                return JSONResponse(status_code=403, content={"detail": "跨站请求已拒绝"})
        username = verify_session(request.cookies.get(COOKIE_NAME))
        if not username:
            return JSONResponse(status_code=401, content={"detail": "需要登录"})
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    if path.startswith("/api/") or path == "/static" or path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return response


# 主页路由 - 服务 Vue 3 SPA
from fastapi.responses import JSONResponse

@app.get("/")
async def read_root(request: Request):
    """提供 Vue 3 SPA 的主页面"""
    if os.path.exists("dist/index.html"):
        return FileResponse("dist/index.html")
    else:
        return JSONResponse(
            status_code=500,
            content={"error": "前端构建产物不存在，请先运行 cd web-ui && npm run build"}
        )


# Catch-all 路由 - 处理所有前端路由（必须放在最后）
@app.get("/{full_path:path}")
async def serve_spa(request: Request, full_path: str):
    """
    Catch-all 路由，将所有非 API 请求重定向到 index.html
    这样可以支持 Vue Router 的 HTML5 History 模式
    """
    # PWA 安装与离线能力所需的根目录静态文件。
    # 必须在通用静态资源 404 判断之前显式提供，否则 Service Worker、
    # Web App Manifest 和图标会被 SPA fallback 拦截。
    pwa_assets = {
        "sw.js": ("application/javascript", {"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"}),
        "manifest.webmanifest": ("application/manifest+json", {"Cache-Control": "no-cache"}),
        "icons/monitor.svg": ("image/svg+xml", {"Cache-Control": "public, max-age=86400"}),
        "icons/monitor-180.png": ("image/png", {"Cache-Control": "public, max-age=86400"}),
    }
    if full_path in pwa_assets:
        asset_path = os.path.join("dist", *full_path.split("/"))
        if os.path.isfile(asset_path):
            media_type, headers = pwa_assets[full_path]
            return FileResponse(asset_path, media_type=media_type, headers=headers)
        return JSONResponse(status_code=404, content={"error": "PWA 资源未找到"})

    # 如果请求的是其他静态资源（如 favicon.ico），返回 404
    if full_path.endswith(('.ico', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.css', '.js', '.json')):
        return JSONResponse(status_code=404, content={"error": "资源未找到"})

    # 其他所有路径都返回 index.html，让前端路由处理
    if os.path.exists("dist/index.html"):
        return FileResponse("dist/index.html")
    else:
        return JSONResponse(
            status_code=500,
            content={"error": "前端构建产物不存在，请先运行 cd web-ui && npm run build"}
        )


if __name__ == "__main__":
    import uvicorn
    from src.infrastructure.config.settings import settings

    print(f"启动新架构应用，端口: {app_settings.server_port}")
    uvicorn.run(app, host="0.0.0.0", port=app_settings.server_port)
