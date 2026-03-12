# API 通知系统设计与实现

## 1. 问题理解

### 1.1 业务背景
企业内部多个业务系统在关键事件发生时，需要调用外部系统供应商提供的 HTTP(S) API 进行通知。

### 1.2 核心需求
- 接收业务系统提交的外部 HTTP 通知请求
- 可靠地投递到目标地址
- 支持不同供应商的不同 API 格式

### 1.3 关键约束
- 业务系统不需要关心外部 API 返回值
- 只需确保通知请求能稳定、可靠地送达

---

## 2. 整体架构与核心设计

### 2.1 系统边界

**在这个系统中解决的问题：**
- HTTP 请求的接收和路由
- 请求的可靠投递（重试、持久化）
- 不同供应商的 API 格式适配
- 投递状态的监控和查询

**明确不解决的问题：**
- 外部 API 的返回值处理（业务系统不关心）
- 通知内容的业务逻辑校验
- 订阅者管理（由业务系统提供）
- 通知的撤回/取消

### 2.2 可靠性设计

**投递语义：至少一次（At-Least-Once）**

采用策略：
1. **持久化存储**：收到请求后先落库，再异步投递
2. **重试机制**：失败后按指数退避策略重试
3. **最大重试次数**：防止无限重试
4. **死信队列**：超过最大重试后进入死信，等待人工处理

### 2.3 技术选型

| 组件 | 选择 | 理由 |
|------|------|------|
| Web 框架 | FastAPI (Python) | 轻量、高性能、易用 |
| 消息队列 | 内存队列 + 持久化 | 简化实现，可演进为 Redis/RabbitMQ |
| 存储 | SQLite | 零配置，适合 MVP，可平滑迁移到 MySQL |
| HTTP Client | httpx | 异步支持，丰富超时配置 |

---

## 3. 核心设计决策

### 3.1 为什么选择"至少一次"语义？

- **业务需求**：通知类场景，漏通知比重复通知更严重
- **实现复杂度**：比"恰好一次"简单很多
- **成本考量**：重复通知可通过业务方幂等处理

### 3.2 为什么不用消息队列中间件？

- MVP 阶段优先验证核心逻辑
- 内存队列 + 持久化可满足当前需求
- 未来可平滑演进到 Redis/RabbitMQ

### 3.3 AI 建议的取舍

**采纳的建议：**
- 请求落库后再投递（保证持久化）
- 重试使用指数退避（避免雪崩）
- 统一响应格式（简化业务方集成）

**未采纳的建議：**
- 分布式事务（过度设计，当前单机足够）
- 完整的监控告警（MVP 阶段简化）
- 多消费者负载均衡（单消费者足够）

---

## 4. API 设计

### 4.1 发送通知

```
POST /api/v1/notifications
Content-Type: application/json

{
    "supplier": "advertisement",
    "endpoint": "https://api.example.com/register",
    "method": "POST",
    "headers": {
        "Authorization": "Bearer xxx",
        "Content-Type": "application/json"
    },
    "body": {
        "user_id": "12345",
        "event": "register_success"
    },
    "callback_id": "optional-callback-id"
}
```

### 4.2 查询状态

```
GET /api/v1/notifications/{notification_id}
```

### 4.3 重试

```
POST /api/v1/notifications/{notification_id}/retry
```

---

## 5. 演进考虑

如果流量或复杂度增长：

1. **存储演进**：SQLite → MySQL/PostgreSQL
2. **队列演进**：内存队列 → Redis Stream / RabbitMQ
3. **投递能力**：单实例 → 多实例消费者
4. **监控**：日志 → Prometheus + Grafana
5. **告警**：重试失败 → 通知到 Slack/钉钉

