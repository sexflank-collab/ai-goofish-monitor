"""
Dashboard 概览路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.dependencies import get_task_service
from src.services.dashboard_service import build_dashboard_snapshot
from src.services.task_service import TaskService


router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
async def get_dashboard_summary(
    task_service: TaskService = Depends(get_task_service),
    activity_limit: int = Query(8, ge=1, le=50),
):
    try:
        tasks = await task_service.get_all_tasks()
        return await build_dashboard_snapshot(tasks, activity_limit=activity_limit)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"加载 dashboard 数据失败: {exc}")
