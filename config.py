"""
配置管理
"""
import os
from typing import Optional
from pydantic import BaseModel


class Config(BaseModel):
    """应用配置"""
    
    # 数据库
    database_url: str = "sqlite+aiosqlite:///./notifications.db"
    
    # HTTP 客户端配置
    http_timeout: float = 30.0
    http_max_retries: int = 3
    
    # 重试配置
    retry_base_delay: float = 1.0  # 基础延迟（秒）
    retry_max_delay: float = 60.0  # 最大延迟（秒）
    retry_max_attempts: int = 5    # 最大重试次数
    
    # 服务器
    host: str = "0.0.0.0"
    port: int = 8000


config = Config()
