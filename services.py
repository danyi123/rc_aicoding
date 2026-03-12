"""
投递服务
"""
import asyncio
import logging
import uuid
from datetime import datetime
from typing import Optional
import httpx
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from config import config
from models import Notification, Status
from schemas import NotificationCreate

logger = logging.getLogger(__name__)


class DeliveryService:
    """通知投递服务"""
    
    def __init__(self):
        self.http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(config.http_timeout),
            follow_redirects=True,
        )
    
    async def close(self):
        """关闭HTTP客户端"""
        await self.http_client.aclose()
    
    async def deliver(self, notification: Notification) -> tuple[bool, Optional[str]]:
        """
        投递通知
        
        Returns:
            (success, error_message)
        """
        try:
            # 构建请求
            request_kwargs = {
                "url": notification.endpoint,
                "headers=notification.headers or {},
                "json" if notification.method.upper() != "GET" else None: notification.body,
            }
            
            # 移除None值
            request_kwargs = {k: v for k, v in request_kwargs.items() if v is not None}
            
            # 发送请求
            response = await self.http_client.request(
                method=notification.method,
                **request_kwargs
            )
            
            # 业务系统不关心返回值，只需确保送达
            # 2xx 都视为成功
            if response.status_code < 400:
                return True, None
            else:
                return False, f"HTTP {response.status_code}"
                
        except httpx.TimeoutException:
            return False, "Timeout"
        except httpx.RequestError as e:
            return False, str(e)
        except Exception as e:
            return False, f"Unexpected error: {str(e)}"
    
    def calculate_delay(self, retry_count: int) -> float:
        """计算指数退避延迟"""
        delay = config.retry_base_delay * (2 ** retry_count)
        return min(delay, config.retry_max_delay)


class NotificationService:
    """通知管理服务"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.delivery_service = DeliveryService()
    
    async def close(self):
        await self.delivery_service.close()
    
    async def create_notification(self, data: NotificationCreate) -> Notification:
        """创建通知"""
        notification_id = str(uuid.uuid4())
        
        notification = Notification(
            notification_id=notification_id,
            supplier=data.supplier,
            endpoint=data.endpoint,
            method=data.method,
            headers=data.headers,
            body=data.body,
            callback_id=data.callback_id,
            status=Status.PENDING,
        )
        
        self.session.add(notification)
        await self.session.commit()
        await self.session.refresh(notification)
        
        return notification
    
    async def get_notification(self, notification_id: str) -> Optional[Notification]:
        """获取通知"""
        result = await self.session.execute(
            select(Notification).where(Notification.notification_id == notification_id)
        )
        return result.scalar_one_or_none()
    
    async def list_notifications(
        self, 
        status: Optional[Status] = None,
        supplier: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> tuple[int, list[Notification]]:
        """查询通知列表"""
        query = select(Notification)
        count_query = select(Notification)
        
        if status:
            query = query.where(Notification.status == status)
            count_query = count_query.where(Notification.status == status)
        
        if supplier:
            query = query.where(Notification.supplier == supplier)
            count_query = count_query.where(Notification.supplier == supplier)
        
        # 计数
        from sqlalchemy import func
        count_result = await self.session.execute(
            select(func.count()).select_from(count_query.subquery())
        )
        total = count_result.scalar()
        
        # 分页查询
        query = query.order_by(Notification.created_at.desc())
        query = query.limit(limit).offset(offset)
        
        result = await self.session.execute(query)
        items = result.scalars().all()
        
        return total, list(items)
    
    async def process_delivery(self, notification: Notification) -> bool:
        """处理投递"""
        # 更新状态为投递中
        notification.status = Status.DELIVERING
        await self.session.commit()
        
        # 执行投递
        success, error_message = await self.delivery_service.deliver(notification)
        
        if success:
            notification.status = Status.SUCCESS
            notification.delivered_at = datetime.utcnow()
        else:
            notification.retry_count += 1
            notification.error_message = error_message
            
            if notification.retry_count >= config.retry_max_attempts:
                notification.status = Status.DEAD
            else:
                notification.status = Status.FAILED
        
        notification.updated_at = datetime.utcnow()
        await self.session.commit()
        
        return success
    
    async def retry_notification(self, notification_id: str) -> Optional[Notification]:
        """重试通知"""
        notification = await self.get_notification(notification_id)
        
        if not notification:
            return None
        
        if notification.status == Status.DEAD:
            raise ValueError("Dead notification cannot be retried")
        
        notification.status = Status.PENDING
        notification.error_message = None
        await self.session.commit()
        
        return notification
    
    async def process_pending_notifications(self, batch_size: int = 10):
        """处理待投递通知（后台任务）"""
        result = await self.session.execute(
            select(Notification)
            .where(Notification.status == Status.PENDING)
            .order_by(Notification.created_at)
            .limit(batch_size)
        )
        
        notifications = result.scalars().all()
        
        for notification in notifications:
            await self.process_delivery(notification)
            # 指数退避
            if notification.status == Status.FAILED:
                delay = self.delivery_service.calculate_delay(notification.retry_count)
                await asyncio.sleep(delay)
