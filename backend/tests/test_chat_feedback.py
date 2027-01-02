"""Feedback must point to a persisted assistant reply, including streamed replies."""
import json
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from app.models.agent import ChatFeedback, ChatSession
from app.services.integrated_runtime import IntegratedAgentRuntime


@pytest.mark.asyncio
async def test_stream_feedback_round_trip(async_client, async_db, auth_headers, test_agent, test_user, monkeypatch):
    async def stream(**kwargs):
        yield "回答"

    async def initialize(runtime):
        runtime.agent = test_agent
        runtime.knowledge = None
        runtime.llm = AsyncMock()
        runtime.llm.chat_stream = stream

    monkeypatch.setattr(IntegratedAgentRuntime, "initialize", initialize)
    url = f"/api/v1/chat/{test_agent.id}"
    response = await async_client.post(url, headers=auth_headers, json={"message": "问题", "stream": True})
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    assert events[-1]["type"] == "done", events
    message_id = events[-1]["message_id"]
    session_id = events[-1]["session_id"]

    async def rate(rating, **extra):
        result = await async_client.post(
            f"{url}/feedback", headers=auth_headers,
            json={"message_id": message_id, "rating": rating, **extra},
        )
        assert result.status_code == 200
        assert result.json()["rating"] == rating

    async def history(**params):
        result = await async_client.get(f"{url}/history", params=params, headers=auth_headers)
        reply = result.json()["messages"][-1]
        assert reply["id"] == message_id
        assert "comment" not in reply
        return reply["feedback"]

    assert await history() is None
    await rate("up", session_id=session_id)
    assert await history() == "up"
    created = (await async_db.scalars(select(ChatFeedback))).one().created_at
    await rate("up")
    await rate("down", session_id=session_id, comment="需要来源")
    assert await history(session_id=session_id) == "down"
    feedback = (await async_db.scalars(select(ChatFeedback).execution_options(populate_existing=True))).one()
    assert feedback.user_id == test_user.external_id
    assert feedback.comment == "需要来源"
    assert feedback.created_at == created
    await rate(None)
    await rate(None)
    assert await history() is None
    assert not (await async_db.scalars(select(ChatFeedback))).all()


@pytest.mark.asyncio
async def test_feedback_rejects_wrong_target_and_invalid_rating(
    async_client, async_db, auth_headers, test_agent, test_user
):
    for sid, owner, agent in [
        ("mine", test_user.external_id, test_agent.id),
        ("theirs", "other", test_agent.id),
        ("different", test_user.external_id, "different-agent"),
    ]:
        async_db.add(ChatSession(
            id=sid, agent_id=agent, user_id=owner,
            messages=[{"id": "question", "role": "user"}, {"id": sid, "role": "assistant"}],
        ))
    await async_db.commit()

    async def submit(**data):
        result = await async_client.post(
            f"/api/v1/chat/{test_agent.id}/feedback", headers=auth_headers, json=data,
        )
        return result.status_code

    for mid in ("question", "theirs", "different", "unknown"):
        assert await submit(message_id=mid, rating="up") == 404
    assert await submit(message_id="mine", rating="up", session_id="theirs") == 404
    assert await submit(message_id="mine", rating="maybe") == 422
    assert await submit(message_id="mine") == 422
    assert not (await async_db.scalars(select(ChatFeedback))).all()
