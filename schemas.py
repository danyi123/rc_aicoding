"""
请求/响应模式
"""
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
from models import Status


class NotificationCreate(BaseModel):
    """创建通知请求"""
    supplier: str = Field(..., description="供应商标识")
    endpoint: str = Field(..., description="目标URL")
    method: str = Field(default="POST", description="HTTP方法")
    headers: Dict[str, str] = Field(default_factory=dict, description="请求头")
    body: Dict[str, Any] = Field(default_factory=dict, description="请求体")
    callback_id: Optional[str] = Field(None, description="业务回调ID")


class NotificationResponse(BaseModel):
    """通知响应"""
    notification_id: str
    supplier: str
    endpoint: str
    method: str
    status: Status
    retry_count: int
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime
    delivered_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class NotificationListResponse(BaseModel):
    """通知列表响应"""
    total: int
    items: list[NotificationResponse]


class ErrorResponse(BaseModel):
    """错误响应"""
    error: str
    detail: Optional[str] = None
