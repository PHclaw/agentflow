"""删除对话记录（#196）：仅限本人，并清理会话上的反馈。"""
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent import Agent, ChatFeedback, ChatSession
from app.models.user import User


@pytest.mark.asyncio
async def test_delete_own_session_removes_feedback_and_keeps_others(
    async_client: AsyncClient,
    auth_headers: dict,
    async_db: AsyncSession,
    test_user: User,
    test_agent: Agent,
):
    other_sid = f"other-{uuid4().hex[:8]}"
    mine = ChatSession(
        id=f"mine-{uuid4().hex[:8]}",
        agent_id=test_agent.id,
        user_id=test_user.external_id,
        messages=[
            {"id": "m1", "role": "user", "content": "问题"},
            {"id": "m2", "role": "assistant", "content": "回答"},
        ],
    )
    other = ChatSession(
        id=other_sid,
        agent_id=test_agent.id,
        user_id=test_user.external_id,
        messages=[{"id": "x1", "role": "user", "content": "保留"}],
    )
    async_db.add_all([mine, other])
    await async_db.commit()
    async_db.add(
        ChatFeedback(
            session_id=mine.id,
            user_id=test_user.external_id,
            message_id="m2",
            rating="up",
        )
    )
    await async_db.commit()

    response = await async_client.delete(
        f"/api/v1/chat/sessions/{mine.id}", headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"ok": True, "session_id": mine.id}
    async_db.expire_all()
    remaining = (await async_db.execute(select(ChatSession))).scalars().all()
    assert [s.id for s in remaining] == [other_sid]
    feedback = (await async_db.execute(select(ChatFeedback))).scalars().all()
    assert feedback == []


@pytest.mark.asyncio
async def test_delete_session_rejects_other_users_and_unknown(
    async_client: AsyncClient,
    auth_headers: dict,
    async_db: AsyncSession,
    test_user: User,
    test_agent: Agent,
):
    foreign_sid = f"foreign-{uuid4().hex[:8]}"
    async_db.add(
        ChatSession(
            id=foreign_sid,
            agent_id=test_agent.id,
            user_id="someone-else",
            messages=[{"id": "a1", "role": "user", "content": "别人的"}],
        )
    )
    await async_db.commit()

    foreign = await async_client.delete(
        f"/api/v1/chat/sessions/{foreign_sid}", headers=auth_headers
    )
    unknown = await async_client.delete(
        "/api/v1/chat/sessions/does-not-exist", headers=auth_headers
    )

    assert foreign.status_code == 404
    assert unknown.status_code == 404
    async_db.expire_all()
    assert await async_db.scalar(
        select(ChatSession).where(ChatSession.id == foreign_sid)
    ) is not None


@pytest.mark.asyncio
async def test_delete_session_requires_auth(async_client: AsyncClient):
    response = await async_client.delete("/api/v1/chat/sessions/any")
    assert response.status_code == 401
