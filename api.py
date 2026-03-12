"""
API 路由
"""
from typing import Optional
from fastapi import FastAPI, HTTPException, Query, BackgroundTasks, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from models import init_db, get_session, Status
from schemas import (
    NotificationCreate, 
    NotificationResponse, 
    NotificationListResponse,
    ErrorResponse
)
from services import NotificationService

app = FastAPI(
    title="API Notification Service",
    description="企业内部 API 通知系统",
    version="1.0.0"
)


@app.on_event("startup")
async def startup():
    """启动时初始化数据库"""
    await init_db()


@app.post(
    "/api/v1/notifications",
    response_model=NotificationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="发送通知"
)
async def create_notification(
    data: NotificationCreate,
    background_tasks: BackgroundTasks,
    session: AsyncSession = None
):
    """
    创建一个通知任务
    
    - **supplier**: 供应商标识
    - **endpoint**: 目标 URL
    - **method**: HTTP 方法
    - **headers**: 请求头
    - **body**: 请求体
    - **callback_id**: 业务回调ID（可选）
    """
    service = NotificationService(session)
    try:
        notification = await service.create_notification(data)
        
        # 异步投递
        background_tasks.add_task(service.process_delivery, notification)
        
        return notification
    finally:
        await service.close()


@app.get(
    "/api/v1/notifications/{notification_id}",
    response_model=NotificationResponse,
    summary="查询通知状态"
)
async def get_notification(
    notification_id: str,
    session: AsyncSession = None
):
    """根据 notification_id 查询通知状态"""
    service = NotificationService(session)
    try:
        notification = await service.get_notification(notification_id)
        
        if not notification:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Notification {notification_id} not found"
            )
        
        return notification
    finally:
        await service.close()


@app.get(
    "/api/v1/notifications",
    response_model=NotificationListResponse,
    summary="查询通知列表"
)
async def list_notifications(
    status: Optional[str] = Query(None, description="状态过滤"),
    supplier: Optional[str] = Query(None, description="供应商标识"),
    limit: int = Query(100, ge=1, le=1000, description="返回数量"),
    offset: int = Query(0, ge=0, description="偏移量"),
    session: AsyncSession = None
):
    """查询通知列表"""
    service = NotificationService(session)
    try:
        status_enum = Status(status) if status else None
        total, items = await service.list_notifications(status_enum, supplier, limit, offset)
        
        return NotificationListResponse(total=total, items=items)
    finally:
        await service.close()


@app.post(
    "/api/v1/notifications/{notification_id}/retry",
    response_model=NotificationResponse,
    summary="重试通知"
)
async def retry_notification(
    notification_id: str,
    background_tasks: BackgroundTasks,
    session: AsyncSession = None
):
    """重试投递失败的通知"""
    service = NotificationService(session)
    try:
        notification = await service.retry_notification(notification_id)
        
        if not notification:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Notification {notification_id} not found"
            )
        
        # 异步投递
        background_tasks.add_task(service.process_delivery, notification)
        
        return notification
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    finally:
        await service.close()


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}
