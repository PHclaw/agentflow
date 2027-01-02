"""
对话 API（整合版）

使用 IntegratedAgentRuntime
"""
import asyncio
import json
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.database import get_db
from ..models.agent import Agent, ChatFeedback, ChatSession
from ..models.subscription import Subscription
from ..services.agent_turn import (
    agent_has_workflow,
    append_turn,
    load_or_create_session,
    run_workflow_turn,
)
from ..services.entitlement import check_chat, consume_chat
from ..services.integrated_runtime import IntegratedAgentRuntime
from ..services.llm import LLMNotConfiguredError, humanize_llm_error
from .auth import get_current_user_id
from .deps import current_subscription

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    stream: bool = False
    #: 「新建对话」：强制另起一段会话，不再复用最近一次
    new_session: bool = False


class ChatResponse(BaseModel):
    response: str
    session_id: str
    message_id: str
    stats: Optional[dict] = None
    #: 工作区新生成的产物，供前端渲染成可下载附件
    files: List[dict] = []


class MultiAgentRequest(BaseModel):
    message: str
    agent_ids: List[str]
    session_id: Optional[str] = None


class FeedbackRequest(BaseModel):
    message_id: str = Field(min_length=1, max_length=36)
    session_id: Optional[str] = None
    rating: Optional[Literal["up", "down"]] = Field(...)  # 显式 null 取消
    comment: Optional[str] = Field(default=None, max_length=2000)


def _session_title(messages: Optional[list], limit: int = 40) -> str:
    """取该会话的第一条用户消息作为标题。

    列表里只有时间戳很难分辨是哪次对话；空会话（刚建还没说话）
    返回空串，由前端显示「（空对话）」。
    """
    for msg in messages or []:
        if msg.get("role") != "user":
            continue
        text = " ".join(str(msg.get("content") or "").split())
        return text[:limit] + ("…" if len(text) > limit else "")
    return ""


# 注意：/sessions 与 /multi-agent 都必须放在 /{agent_id} 之前，否则会被匹配成 agent_id
@router.get("/sessions")
async def list_all_sessions(
    limit: int = 50,
    offset: int = 0,
    agent_id: Optional[str] = None,
    keyword: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """该用户的全部对话记录（跨 Agent），按最近更新排序。

    在分页前匹配展示标题、消息正文或 Agent 名，不搜索消息 ID 等元数据。
    """
    stmt = (
        select(ChatSession, Agent.name)
        .outerjoin(Agent, ChatSession.agent_id == Agent.id)
        .where(ChatSession.user_id == user_id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
    )
    if agent_id:
        stmt = stmt.where(ChatSession.agent_id == agent_id)

    needle = (keyword or "").strip().casefold()
    page = []
    total = 0
    # 跨 SQLite / PostgreSQL 读取 JSON 正文，分批处理以免全部历史同时驻留内存。
    rows = await db.stream(stmt.execution_options(yield_per=100))
    async for session, name in rows:
        if not session.messages:
            continue
        name = name or "（已删除的 Agent）"
        if needle and not (
            needle in name.casefold()
            or needle in _session_title(session.messages).casefold()
            or any(needle in str(m.get("content") or "").casefold() for m in session.messages)
        ):
            continue
        if offset <= total < offset + limit:
            page.append((session, name))
        total += 1

    return {
        "sessions": [
            {
                "id": s.id,
                "agent_id": s.agent_id,
                "agent_name": name,
                "title": _session_title(s.messages),
                "message_count": len(s.messages),
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "updated_at": s.updated_at.isoformat() if s.updated_at else None,
            }
            for s, name in page
        ],
        "total": total,
    }


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    """删除当前用户的一段对话记录，并清理该会话上的反馈。"""
    session = await db.scalar(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == user_id,
        )
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    await db.execute(delete(ChatFeedback).where(ChatFeedback.session_id == session_id))
    await db.delete(session)
    await db.commit()
    return {"ok": True, "session_id": session_id}


# 注意：/multi-agent 必须放在 /{agent_id} 之前，否则会被匹配为 agent_id
@router.post("/multi-agent")
async def multi_agent_chat(
    data: MultiAgentRequest,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
    sub: Subscription = Depends(current_subscription),
):
    """
    多 Agent 协作

    使用 agent-orchestrator 协调多个 Agent
    """
    if not data.agent_ids:
        raise HTTPException(status_code=400, detail="agent_ids is required")

    # 多 Agent 一次要调多个模型，开销比单轮对话大得多，更要先卡额度
    await check_chat(db, sub, None)

    try:
        # 使用第一个 agent 作为主运行时
        runtime = IntegratedAgentRuntime(
            agent_id=data.agent_ids[0],
            db=db,
            user_id=user_id,
        )

        await runtime.initialize()

        results = await runtime.multi_agent_chat(
            message=data.message,
            agent_ids=data.agent_ids,
            session_id=data.session_id,
        )

        await consume_chat(db, sub, None)
        await db.commit()

        return {
            "results": results,
            "session_id": runtime.session.id if runtime.session else None,
        }

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Multi-agent error: {str(e)}")


async def _run_workflow_chat(
    agent: Agent,
    data: ChatRequest,
    db: AsyncSession,
    user_id: str,
    sub: Subscription,
):
    """工作流模式的对话：执行画布上的编排，把结果作为回复返回。"""
    if data.stream:
        async def generate_sse():
            try:
                session = await load_or_create_session(db, agent.id, user_id, data.session_id, data.new_session)
                yield f"data: {json.dumps({'type': 'session', 'session_id': session.id})}\n\n"

                turn = await run_workflow_turn(agent, data.message, db)

                message_id = append_turn(session, data.message, turn.content, turn.files)
                agent.message_count = (agent.message_count or 0) + 1
                # 跑完再计数：这一轮模型已经真的花过钱了
                await consume_chat(db, sub, agent)
                await db.commit()

                # 工作流是一口气执行完的，这里分片下发以保留流式观感
                for i in range(0, len(turn.content), 24):
                    chunk = turn.content[i:i + 24]
                    yield f"data: {json.dumps({'type': 'chunk', 'content': chunk}, ensure_ascii=False)}\n\n"
                    await asyncio.sleep(0.01)

                # files 必须带上：智能体节点生成的工作区产物要能作为附件下载，
                # 否则用户只会看到「已生成 xxx.md」却找不到文件
                yield f"data: {json.dumps({'type': 'done', 'content': turn.content, 'session_id': session.id, 'message_id': message_id, 'files': turn.files}, ensure_ascii=False)}\n\n"

            except Exception as e:
                yield f"data: {json.dumps({'type': 'error', 'error': humanize_llm_error(e)}, ensure_ascii=False)}\n\n"

        return StreamingResponse(
            generate_sse(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    try:
        session = await load_or_create_session(db, agent.id, user_id, data.session_id, data.new_session)
        turn = await run_workflow_turn(agent, data.message, db)

        message_id = append_turn(session, data.message, turn.content, turn.files)
        agent.message_count = (agent.message_count or 0) + 1
        await consume_chat(db, sub, agent)
        await db.commit()

        return ChatResponse(
            response=turn.content,
            message_id=message_id,
            session_id=session.id,
            files=turn.files,
            stats={"engine": "workflow", "failed_nodes": turn.failed_nodes},
        )
    except LLMNotConfiguredError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=humanize_llm_error(e))


@router.post("/{agent_id}", response_model=ChatResponse)
async def chat(
    agent_id: str,
    data: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
    sub: Subscription = Depends(current_subscription),
):
    """
    与 Agent 对话

    执行体按「该 Agent 是否配置了工作流」分流：
    - 配置了工作流 -> 按画布编排执行（见 services/agent_turn）
    - 未配置       -> 维持原有 IntegratedAgentRuntime 链路

    未配置工作流的 Agent 行为完全不变。
    """
    agent = await db.get(Agent, agent_id)
    if not agent or agent.user_id != user_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    # 先卡额度再跑模型。反过来做的话，模型调用是真金白银，
    # 等它跑完再拒绝，钱已经花了，用户还会白看到一次回复。
    await check_chat(db, sub, agent)

    if agent_has_workflow(agent):
        return await _run_workflow_chat(agent, data, db, user_id, sub)

    # 流式对话
    if data.stream:
        async def generate_sse():
            try:
                runtime = IntegratedAgentRuntime(
                    agent_id=agent_id,
                    db=db,
                    user_id=user_id,
                )
                await runtime.initialize()

                # 加载或创建会话
                await runtime._load_or_create_session(data.session_id)

                # 发送 session_id
                yield f"data: {json.dumps({'type': 'session', 'session_id': runtime.session.id})}\n\n"

                # 获取历史 + RAG 上下文
                from ..integrations.prompts_outputs import prompt_manager
                from ..integrations.tools_memory import ConversationMemory, MemoryManager

                memory = ConversationMemory(
                    session_id=runtime.session.id,
                    memory_manager=MemoryManager()
                )
                history = await memory.get_history()

                context = ""
                if runtime.knowledge:
                    context = await runtime.knowledge.get_context(data.message)

                messages = prompt_manager.build_messages(
                    template_name=runtime.agent.template or "qa",
                    user_message=data.message,
                    history=history,
                    context=context
                )

                temperature = 0.7
                if runtime.agent.model_config:
                    temperature = runtime.agent.model_config.get("temperature", 0.7)

                # 流式调用 LLM
                full_response = ""
                async for chunk in runtime.llm.chat_stream(
                    messages=messages,
                    temperature=temperature,
                ):
                    full_response += chunk
                    yield f"data: {json.dumps({'type': 'chunk', 'content': chunk})}\n\n"

                # 保存记忆
                await memory.add_message("user", data.message)
                await memory.add_message("assistant", full_response)
                message_id = append_turn(runtime.session, data.message, full_response)

                # 更新统计
                runtime.agent.message_count = (runtime.agent.message_count or 0) + 1
                # 流式路径的模型调用发生在响应返回之后，用量只能在这里累加。
                # 放在 try 内而非 finally：LLM 报错时走 except 分支，不该计费。
                await consume_chat(db, sub, agent)
                await db.commit()

                # 发送完成
                yield f"data: {json.dumps({'type': 'done', 'content': full_response, 'session_id': runtime.session.id, 'message_id': message_id})}\n\n"

            except Exception as e:
                # 界面会原样展示这个字符串，必须翻译成用户能行动的中文提示
                yield f"data: {json.dumps({'type': 'error', 'error': humanize_llm_error(e)}, ensure_ascii=False)}\n\n"

        return StreamingResponse(
            generate_sse(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    # 非流式对话
    try:
        runtime = IntegratedAgentRuntime(
            agent_id=agent_id,
            db=db,
            user_id=user_id,
        )

        await runtime.initialize()

        response = await runtime.chat(
            message=data.message,
            session_id=data.session_id,
            stream=False,
        )

        stats = await runtime.get_stats()
        message_id = append_turn(runtime.session, data.message, response)

        await consume_chat(db, sub, agent)
        await db.commit()

        return ChatResponse(
            response=response,
            message_id=message_id,
            session_id=runtime.session.id,
            stats=stats,
        )

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except LLMNotConfiguredError as e:
        # 属于配置缺失而非服务故障，用 503 让前端能区分并提供引导
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=humanize_llm_error(e))


@router.post("/{agent_id}/with-tools", response_model=ChatResponse)
async def chat_with_tools(
    agent_id: str,
    data: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
    sub: Subscription = Depends(current_subscription),
):
    """
    带工具调用的对话

    使用 agent-tool-registry 管理工具
    """
    # 工具调用往往要跑好几轮模型，比普通对话更贵，先卡额度
    await check_chat(db, sub, None)

    try:
        runtime = IntegratedAgentRuntime(
            agent_id=agent_id,
            db=db,
            user_id=user_id,
        )

        await runtime.initialize()

        response = await runtime.chat_with_tools(
            message=data.message,
            session_id=data.session_id,
        )

        stats = await runtime.get_stats()
        message_id = append_turn(runtime.session, data.message, response)

        await consume_chat(db, sub, None)
        await db.commit()

        return ChatResponse(
            response=response,
            message_id=message_id,
            session_id=runtime.session.id,
            stats=stats,
        )

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except LLMNotConfiguredError as e:
        # 属于配置缺失而非服务故障，用 503 让前端能区分并提供引导
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=humanize_llm_error(e))


@router.get("/{agent_id}/history")
async def get_chat_history(
    agent_id: str,
    session_id: Optional[str] = None,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """获取对话历史"""
    # 验证 Agent 存在
    agent = await db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    stmt = select(ChatSession).where(
        ChatSession.agent_id == agent_id,
        ChatSession.user_id == user_id,
    )
    if session_id:
        stmt = stmt.where(ChatSession.id == session_id)
    else:
        stmt = stmt.order_by(ChatSession.updated_at.desc()).limit(1)
    session = (await db.execute(stmt)).scalar_one_or_none()
    if not session:
        if session_id:
            raise HTTPException(status_code=404, detail="Session not found")
        return {"session_id": None, "agent_id": agent_id, "messages": []}

    messages = session.messages or []
    if not session_id:
        messages = messages[-limit:]
    ratings = dict((await db.execute(
        select(ChatFeedback.message_id, ChatFeedback.rating).where(
            ChatFeedback.session_id == session.id, ChatFeedback.user_id == user_id,
        )
    )).all())
    return {
        "session_id": session.id,
        "agent_id": agent_id,
        "messages": [
            {**m, "feedback": ratings.get(m.get("id"))} if m.get("role") == "assistant" else m
            for m in messages
        ],
        "created_at": session.created_at.isoformat() if session.created_at else None,
        "updated_at": session.updated_at.isoformat() if session.updated_at else None,
    }


@router.get("/{agent_id}/sessions")
async def list_sessions(
    agent_id: str,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """获取 Agent 的会话列表"""
    # 验证 Agent 存在
    agent = await db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    stmt = select(ChatSession).where(
        ChatSession.agent_id == agent_id,
        ChatSession.user_id == user_id,
    ).order_by(ChatSession.updated_at.desc()).offset(offset).limit(limit)

    result = await db.execute(stmt)
    sessions = result.scalars().all()

    # 总数
    count_stmt = select(func.count(ChatSession.id)).where(
        ChatSession.agent_id == agent_id,
        ChatSession.user_id == user_id,
    )
    total = await db.scalar(count_stmt) or 0

    return {
        "sessions": [
            {
                "id": s.id,
                "agent_id": s.agent_id,
                "agent_name": agent.name,
                "title": _session_title(s.messages),
                "message_count": len(s.messages) if s.messages else 0,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "updated_at": s.updated_at.isoformat() if s.updated_at else None,
            }
            for s in sessions
        ],
        "total": total,
    }


@router.post("/{agent_id}/feedback")
async def submit_feedback(
    agent_id: str,
    data: FeedbackRequest,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """提交对话反馈（点赞/点踩）"""
    # 旧客户端只传消息 ID；新客户端同时传会话 ID，避免扫描该 Agent 的全部历史。
    stmt = select(ChatSession).where(ChatSession.user_id == user_id, ChatSession.agent_id == agent_id)
    if data.session_id:
        stmt = stmt.where(ChatSession.id == data.session_id)
    sessions = await db.scalars(stmt)
    session = next((
        s for s in sessions
        if any(m.get("id") == data.message_id and m.get("role") == "assistant" for m in s.messages or [])
    ), None)
    if not session:
        raise HTTPException(status_code=404, detail="Message not found")

    key = {"session_id": session.id, "user_id": user_id, "message_id": data.message_id}
    if data.rating is None:
        await db.execute(delete(ChatFeedback).filter_by(**key))
    else:
        # 原子写入，重复提交或切换赞踩均保留第一次反馈的创建时间。
        insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
        values = {"rating": data.rating, "comment": data.comment}
        await db.execute(
            insert(ChatFeedback).values(**key, **values)
            .on_conflict_do_update(index_elements=list(key), set_=values)
        )
    await db.commit()
    return {
        "status": "success",
        "message_id": data.message_id,
        "rating": data.rating,
    }


@router.get("/{agent_id}/stats")
async def get_agent_stats(
    agent_id: str,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """
    获取 Agent 统计信息

    包括消息计数、追踪数据等
    """
    try:
        runtime = IntegratedAgentRuntime(
            agent_id=agent_id,
            db=db,
            user_id=user_id,
        )

        await runtime.initialize()

        stats = await runtime.get_stats()

        return stats

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
