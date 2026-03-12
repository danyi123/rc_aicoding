"""
简单的 API 测试
"""
import asyncio
import httpx
from sqlalchemy import text


async def test_api():
    """测试 API 功能"""
    base_url = "http://localhost:8000"
    
    async with httpx.AsyncClient() as client:
        # 1. 健康检查
        resp = await client.get(f"{base_url}/health")
        print(f"Health check: {resp.json()}")
        
        # 2. 创建通知
        notification_data = {
            "supplier": "advertisement",
            "endpoint": "https://httpbin.org/post",
            "method": "POST",
            "headers": {"Content-Type": "application/json"},
            "body": {"user_id": "12345", "event": "register_success"},
            "callback_id": "callback_001"
        }
        resp = await client.post(f"{base_url}/api/v1/notifications", json=notification_data)
        print(f"Create notification: {resp.json()}")
        notification_id = resp.json()["notification_id"]
        
        # 3. 查询通知
        resp = await client.get(f"{base_url}/api/v1/notifications/{notification_id}")
        print(f"Get notification: {resp.json()}")
        
        # 4. 查询列表
        resp = await client.get(f"{base_url}/api/v1/notifications")
        print(f"List notifications: {resp.json()}")


if __name__ == "__main__":
    asyncio.run(test_api())
