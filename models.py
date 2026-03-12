"""
数据模型
"""
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any
from sqlalchemy import Column, String, Integer, Text, DateTime, JSON, Enum as SQLEnum
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import declarative_base, sessionmaker

from config import config

Base = declarative_base()


class Status(str, Enum):
    """通知状态"""
    PENDING = "pending"         # 待投递
    DELIVERING = "delivering"   # 投递中
    SUCCESS = "success"         # 投递成功
    FAILED = "failed"           # 投递失败（可重试）
    DEAD = "dead"               # 死信（不可重试）


class Notification(Base):
    """通知记录"""
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    notification_id = Column(String(64), unique=True, index=True, nullable=False)
    supplier = Column(String(64), nullable=False, index=True)
    endpoint = Column(String(512), nullable=False)
    method = Column(String(16), default="POST")
    headers = Column(JSON, default=dict)
    body = Column(JSON, default=dict)
    callback_id = Column(String(64), nullable=True)
    
    status = Column(SQLEnum(Status), default=Status.PENDING, index=True)
    retry_count = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    delivered_at = Column(DateTime, nullable=True)


# 数据库引擎
engine = create_async_engine(config.database_url, echo=False)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db():
    """初始化数据库"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncSession:
    """获取数据库会话"""
    async with async_session() as session:
        yield session
