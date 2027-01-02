# AgentFlow API 文档

## 概述

AgentFlow 是一个零代码 AI Agent 部署平台，支持：
- 多种 LLM 后端（OpenAI、Anthropic、本地模型）
- RAG 知识库
- 工具调用
- 多 Agent 协作
- 完整的可观测性

## 基础 URL

```
http://localhost:8000/api/v1
```

## 认证

所有 API 需要在 Header 中携带 JWT Token：

```
Authorization: Bearer <token>
```

---

## API 端点

### 认证

#### POST /auth/register

注册新用户

**Request:**
```json
{
  "email": "user@example.com",
  "username": "username",
  "password": "password123"
}
```

**Response:**
```json
{
  "id": "user-uuid",
  "email": "user@example.com",
  "username": "username",
  "access_token": "jwt-token"
}
```

#### POST /auth/login

登录

**Request:**
```json
{
  "email": "user@example.com",
  "password": "password123"
}
```

**Response:**
```json
{
  "access_token": "jwt-token",
  "token_type": "bearer"
}
```

---

### Agent 管理

#### GET /agents

获取用户的 Agent 列表

**Response:**
```json
{
  "agents": [
    {
      "id": "agent-uuid",
      "name": "My Agent",
      "description": "Description",
      "model_config": {
        "provider": "openai",
        "model": "gpt-4o-mini"
      },
      "message_count": 100,
      "created_at": "2026-05-07T00:00:00Z"
    }
  ]
}
```

#### POST /agents

创建 Agent

**Request:**
```json
{
  "name": "My Agent",
  "description": "A helpful assistant",
  "model_config": {
    "provider": "openai",
    "model": "gpt-4o-mini"
  },
  "temperature": 0.7,
  "template": "qa",
  "knowledge_base_id": "kb-uuid"
}
```

#### GET /agents/{agent_id}

获取 Agent 详情

#### PUT /agents/{agent_id}

更新 Agent

#### DELETE /agents/{agent_id}

删除 Agent

---

### 对话

#### GET /chat/sessions

获取当前用户的非空对话，按最近更新排序。可传 `agent_id` 限定 Agent。
`keyword` 忽略首尾空格和大小写，匹配标题、消息正文或 Agent 名，省略或全空白时不筛选。
返回 `sessions` 和筛选后的总数 `total`，再按 `limit`（默认 50）、`offset`（默认 0）分页。

#### DELETE /chat/sessions/{session_id}

删除当前用户的一段对话记录，并一并清理该会话上的反馈。别人的或不存在的会话返回 404；成功后返回 `{"ok": true, "session_id": "..."}`。

#### POST /chat/{agent_id}

与 Agent 对话（整合版）

**Request:**
```json
{
  "message": "Hello, how can you help me?",
  "session_id": "session-uuid",
  "stream": false
}
```

**Response:**
```json
{
  "response": "Hello! I'm here to help you...",
  "session_id": "session-uuid",
  "stats": {
    "agent_id": "agent-uuid",
    "message_count": 101,
    "tracing": {
      "total_spans": 5,
      "total_duration_ms": 1234
    }
  }
}
```

**特性：**
- 自动追踪对话（agent-observability）
- 使用提示词模板（agent-prompt-templates）
- 解析输出（agent-output-parser）
- 管理记忆（agent-memory-store）

#### POST /chat/{agent_id}/with-tools

带工具调用的对话

**Request:**
```json
{
  "message": "Search for the latest news about AI",
  "session_id": "session-uuid"
}
```

**Response:**
```json
{
  "response": "Here are the latest AI news...",
  "session_id": "session-uuid",
  "stats": {...}
}
```

#### POST /chat/multi-agent

多 Agent 协作

**Request:**
```json
{
  "message": "Analyze this data and create a report",
  "agent_ids": ["agent-1", "agent-2", "agent-3"],
  "session_id": "session-uuid"
}
```

**Response:**
```json
{
  "results": {
    "result": "Final output from multi-agent collaboration"
  },
  "session_id": "session-uuid"
}
```

#### POST /chat/{agent_id}/feedback

仅接受当前用户在该 Agent 会话中的助手消息。使用回复或 SSE `done` 的 `message_id`、`session_id`，
传 `rating` 为 `"up"`、`"down"` 或显式 `null`（取消），可附 `comment`（最多 2000 字符）。
兼容仅传消息 ID 和评分的旧调用。重复提交更新同一条记录，目标不可用时返回 404。
`GET /chat/{agent_id}/history` 中的助手消息带有 `feedback`（`"up"`、`"down"` 或 `null`），不返回评语。

#### GET /chat/{agent_id}/stats

获取 Agent 统计信息

---

### 智能体群聊

所有群聊接口需要 `Authorization: Bearer <token>`，且仅允许访问**群创建者本人**的群（否则 404）。

#### 群管理

| 方法 | 路径 | 说明 |
|:--|:--|:--|
| GET | `/groups` | 当前用户的群列表 |
| POST | `/groups` | 创建群 |
| GET | `/groups/{group_id}` | 群详情（含成员与设置） |
| PATCH | `/groups/{group_id}` | 更新群名 / 成员 / 路由模式 / 设置 |
| DELETE | `/groups/{group_id}` | 删除群 |
| DELETE | `/groups/{group_id}/members/{agent_id}` | 移出成员 |

`POST /groups` 请求体：

```json
{
  "name": "内容小组",
  "description": "协作示例",
  "agent_ids": ["agent-uuid-1", "agent-uuid-2"],
  "route_mode": "auto",
  "settings": {"collaboration_mode": "chain", "max_speakers": 3, "auto_recruit": true}
}
```

`route_mode` 取值：`auto`（自动指派）/ `manual`（手动 @ 指定）/ `off`（全员回复）。

#### 消息

#### GET /groups/{group_id}/messages

拉取群历史，按消息 id 升序返回。

| 查询参数 | 类型 | 默认 | 说明 |
|:--|:--|:--|:--|
| `limit` | int | 100 | 单页条数，上限 200 |
| `before_id` | int | — | 分页游标：只返回 id 小于该值的消息（加载更早消息） |
| `keyword` | str | — | 按内容关键词过滤 |

**Response:**
```json
{
  "messages": [
    {
      "id": 42,
      "sender_type": "agent",
      "sender_id": "agent-uuid",
      "sender_name": "市场分析专员",
      "content": "……",
      "meta": {"files": [{"name": "成片.mp4", "path": "clip.mp4", "url": "/api/v1/pi/{agent_id}/files/clip.mp4"}]},
      "created_at": "2026-12-26T10:00:00Z"
    }
  ]
}
```

#### POST /groups/{group_id}/messages（SSE）

发送消息并以 `text/event-stream` 逐条下发事件。

**Request:**
```json
{
  "content": "给智能客服产品做一套上线方案",
  "agent_id": null,
  "reply_to": null,
  "execution_mode": "llm",
  "file_names": [],
  "mention_all": false
}
```

- `agent_id`：指定由谁回复；留空走路由。
- `reply_to`：引用（飞书式）的本群消息 id。
- `execution_mode`：`llm`（纯大模型，快）/ `pi`（PiAgent，可读写工作区、生成真实文件）。
- `file_names`：随消息交付给接手成员的群文件 `stored_name` 列表。
- `mention_all`：@ 全体标记，不触发所有人分别回复。

**SSE 事件**（每行 `data: <json>`）：

| `type` | 说明 |
|:--|:--|
| `routing` | 开始判断由谁接手 |
| `route_decision` | 路由结果与理由 |
| `mode_switch` | 路由模式切换提示 |
| `agent_start` | 某成员开始执行（含 `agent_id` / `agent`） |
| `agent_chunk` | LLM 模式流式文本片段（`text`） |
| `thinking` | PiAgent 思考片段（`content`） |
| `tool_call` | PiAgent 工具调用（`content`） |
| `log` | 执行阶段日志（`content`） |
| `text` | PiAgent 实时正文片段（`content`），前端累积到气泡 |
| `agent_done` | 某成员完成（`content` 为最终完整文本，`files` 为产物列表） |
| `handoff` | 协作接力 / 自动补人提示 |
| `system_message` | 系统消息（如路由说明、取消提示） |
| `error` | 执行失败（`content` 为失败原因） |
| `done` | 本轮结束 |

前端消费示例：

```js
const res = await fetch(`/api/v1/groups/${groupId}/messages`, {
  method: 'POST',
  headers: { 'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json' },
  body: JSON.stringify({ content: '整理资料' }),
})
const reader = res.body.getReader()
const decoder = new TextDecoder()
let buf = ''
while (true) {
  const { value, done } = await reader.read()
  if (done) break
  buf += decoder.decode(value, { stream: true })
  let idx
  while ((idx = buf.indexOf('\n\n')) !== -1) {
    const frame = buf.slice(0, idx)
    buf = buf.slice(idx + 2)
    for (const line of frame.split('\n')) {
      if (!line.startsWith('data:')) continue
      const evt = JSON.parse(line.slice(5).trim())
      if (evt.type === 'text') appendBubbleText(evt.content)
      if (evt.type === 'agent_done') finalizeBubble(evt.content, evt.files)
    }
  }
}
```

#### POST /groups/{group_id}/cancel

客户端点「取消」时先调用本接口落一条「已取消」系统消息，再 abort SSE；SSE 断开会由 PiAgent 运行时的 `finally` 终止子进程。

**Request:**
```json
{"reply_to": 42}
```

**Response:**
```json
{"ok": true, "id": 99, "content": "体验用户 已取消本次执行"}
```

#### 消息编辑 / 删除 / 表情 / 已读

| 方法 | 路径 | 说明 |
|:--|:--|:--|
| PATCH | `/groups/{group_id}/messages/{message_id}` | 编辑消息（`{"content": "..."}`，1–8000 字） |
| DELETE | `/groups/{group_id}/messages/{message_id}` | 撤回消息 |
| POST | `/groups/{group_id}/messages/{message_id}/reactions` | 表情回应（`{"emoji": "👍"}`） |
| POST | `/groups/{group_id}/messages/{message_id}/read` | 单条已读，返回 `{"ok": true}`，保留首次已读时间 |
| POST | `/groups/{group_id}/read-all` | 全部已读，返回 `{"ok": true, "count": N}`（`count` 为群消息总数） |
| GET | `/groups/{group_id}/unread` | 未读信息 |

#### 群文件

| 方法 | 路径 | 说明 |
|:--|:--|:--|
| POST | `/groups/{group_id}/files` | 上传文件（`multipart/form-data`，字段 `file`） |
| GET | `/groups/{group_id}/files/{stored_name}` | 下载群文件 |

---

### PiAgent 工作模式

需先在 `backend/.env` 设置 `PIAGENT_ENABLED=true`（默认关闭，未启用时返回 503）。

| 方法 | 路径 | 说明 |
|:--|:--|:--|
| GET | `/pi/status` | 引擎状态（是否可用、技能列表等） |
| POST | `/pi/{agent_id}/run` | 非流式执行，返回最终文本与产物列表 |
| POST | `/pi/{agent_id}/stream` | 流式执行（SSE：`log` / `thinking` / `text` / `tool_call` / `done` / `error`） |
| GET | `/pi/{agent_id}/workspace` | 查看工作区文件 |
| GET | `/pi/{agent_id}/files/{file_path}` | 下载工作区产物 |

`POST /pi/{agent_id}/run` 与 `/stream` 请求体：

```json
{
  "message": "生成一份产品 PPT",
  "session_id": null,
  "new_session": false,
  "skills": ["ppt"],
  "timeout": 180
}
```

- `session_id`：复用已有会话；不传则取该 Agent 最近一次会话。
- `new_session`：为 true 强制新建会话。
- `skills`：指定使用的技能 slug 列表。
- `timeout`：单次执行超时秒数。

`/stream` 的 `done` 事件携带 `content`（最终文本）、`files`（新增产物列表）与 `session_id`。任务结束后会自动清理本次生成的 `build/` / `frames/` 等中间目录（可通过 `PIAGENT_PRUNE_INTERMEDIATE_DIRS=false` 关闭）。

---

### 知识库

#### GET /knowledge

获取知识库列表

#### POST /knowledge

创建知识库

**Request:**
```json
{
  "name": "My Knowledge Base",
  "description": "Company documents",
  "embedding_model": "text-embedding-3-small"
}
```

#### POST /knowledge/{kb_id}/documents

上传文档

**Request:** `multipart/form-data`
- `file`: 文档文件（PDF、TXT、MD、DOCX）

#### POST /knowledge/search

搜索知识库

**Request:**
```json
{
  "kb_ids": ["kb-id"],
  "query": "What is the company policy?",
  "top_k": 5
}
```

**Response:**
```json
{
  "results": [
    {
      "chunk_id": "7:0",
      "content": "The company policy states...",
      "score": 0.85,
      "metadata": {
        "source": "policy.pdf",
        "page": 1
      }
    }
  ]
}
```

片段标识 `chunk_id` 由文档 ID 和从 0 开始的分块序号组成。旧索引缺少分块序号时返回 `null`，重建索引后再做片段标注。

#### POST /knowledge/rerank

传入 `query`、同一次检索得到的 `results` 和 `top_n`。返回的片段保留原字段，并按 `rerank_score` 降序排列。模型不可用时返回原顺序，带 `fallback: true`。

#### 知识库页面的检索测试

选择知识库后，可单条检索或上传 JSON 数组批量评估（最多 50 题、1 MB）。问答集在浏览器中解析，只有问题和检索候选会发往现有接口。导出的 JSON 包含题目、候选原文、分数、名次和汇总，注意保管。

```json
[
  {"question": "开放时间？", "answer": "上午九点"},
  {"question": "如何预约？", "relevant_chunk_ids": ["7:0", "7:2"]}
]
```

- 勾选对比后，从同一批最多 2K 个候选中分别取重排前后的前 K 个。
- Recall@K 是每题命中的不同标注片段数除以该题标注总数，再逐题取平均。前 K 条有缺失 ID 时该题不计此项。
- 文本命中率统计包含连续参考答案的题目比例，忽略大小写并合并连续空白。两类标注可同时提供。
- 无匹配按 0 分，检索失败不参与均值。重排失败保留原始成绩，配对对比只统计两边都有成绩的题。

---

### 模板

#### GET /templates

获取提示词模板列表

**Response:**
```json
{
  "templates": [
    {
      "name": "qa",
      "description": "Question answering template",
      "variables": ["context", "question"]
    },
    {
      "name": "cot",
      "description": "Chain of thought template",
      "variables": ["context", "question"]
    }
  ]
}
```

---

### Skill 广场

预置技能（Excel / PDF / PPT / 会议纪要 / 统计分析等）的浏览与调用。

| 方法 | 路径 | 说明 |
|:--|:--|:--|
| GET | `/skills/plaza` | Skill 广场列表（支持 `specialty` / `category` 过滤） |
| GET | `/skills/{id}` | Skill 详情（含变量定义） |
| POST | `/skills/{id}/call` | 调用 Skill（传变量） |
| POST | `/skills/{id}/call-with-files` | 带文件调用 Skill |
| POST | `/skills/resolve` | 按任务文本自动选型 Skill |

生成的 xlsx / png / pdf 等产物通过 `/static/generated/` 下载。

---

### 计费

#### GET /billing/subscription

获取订阅信息

#### POST /billing/checkout

创建 Stripe Checkout Session

**Request:**
```json
{
  "price_id": "price-uuid"
}
```

**Response:**
```json
{
  "checkout_url": "https://checkout.stripe.com/..."
}
```

---

## 整合的 Agent-* 库

AgentFlow 整合了以下 agent-* 库：

| 库 | 功能 | 整合位置 |
|---|---|---|
| agent-config-loader | 多环境配置 | integrations/__init__.py |
| agent-observability | 追踪/可观测性 | integrations/__init__.py |
| agent-prompt-templates | 提示词模板 | integrations/prompts_outputs.py |
| agent-output-parser | 输出解析 | integrations/prompts_outputs.py |
| agent-tool-registry | 工具管理 | integrations/tools_memory.py |
| agent-memory-store | 记忆管理 | integrations/tools_memory.py |
| agent-orchestrator | 多 Agent 编排 | services/integrated_runtime.py |

---

## 错误处理

所有错误响应格式：

```json
{
  "detail": "Error message"
}
```

常见错误码：
- `400` - 请求参数错误
- `401` - 未认证
- `402` - 配额超限（订阅套餐消息 / Agent 数量用尽；使用自己在「模型配置」里配置的 API 时不计入消息额度）
- `403` - 无权限
- `404` - 资源不存在
- `500` - 服务器错误

---

## WebSocket

实时对话支持：

```
ws://localhost:8000/api/v1/ws/chat/{agent_id}
```

**Message:**
```json
{
  "type": "message",
  "content": "Hello"
}
```

**Response (stream):**
```json
{
  "type": "token",
  "content": "Hello"
}
{
  "type": "token",
  "content": "!"
}
{
  "type": "done",
  "content": "Hello! How can I help you?"
}
```

---

## 开发

### 安装

```bash
cd backend
pip install -r requirements.txt
```

### 运行测试

```bash
pytest --cov=app
```

### 启动开发服务器

```bash
uvicorn app.main:app --reload
```

### 环境变量

创建 `.env` 文件：

```env
DATABASE_URL=postgresql+asyncpg://user:pass@localhost/agentflow
REDIS_URL=redis://localhost:6379
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
STRIPE_SECRET_KEY=sk_...
```
