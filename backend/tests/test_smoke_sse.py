"""backend/_sse_text.py：冒烟脚本用来拼正文的 SSE 解析（issue #113）"""
import json
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from _sse_text import sse_errors, sse_events, sse_text
from app.models.agent import Agent
from app.models.user import User


def _sse(*events):
    return ''.join(f"data: {json.dumps(e, ensure_ascii=False)}\n\n" for e in events)


def test_single_chat_chunks_are_joined():
    raw = _sse(
        {'type': 'session', 'session_id': 's1'},
        {'type': 'chunk', 'content': '你好，'},
        {'type': 'chunk', 'content': '我是客服。'},
        {'type': 'done', 'content': '你好，我是客服。', 'session_id': 's1'},
    )
    assert sse_text(raw) == '你好，我是客服。'


def test_done_content_is_used_when_no_chunk_arrived():
    raw = _sse({'type': 'session', 'session_id': 's1'}, {'type': 'done', 'content': '完整回复', 'session_id': 's1'})
    assert sse_text(raw) == '完整回复'


def test_group_chat_agent_chunk_text_is_joined():
    raw = _sse(
        {'type': 'agent_chunk', 'agent_id': 'a1', 'text': '群聊'},
        {'type': 'agent_chunk', 'agent_id': 'a1', 'text': '回复'},
        {'type': 'agent_done', 'agent_id': 'a1', 'content': '群聊回复'},
        {'type': 'done'},
    )
    assert sse_text(raw) == '群聊回复'


def test_retired_event_names_are_not_read():
    # 旧脚本认的 content / delta 早已不发了；新解析不再依赖它们。
    raw = _sse({'type': 'content', 'content': '旧格式'}, {'type': 'delta', 'content': '旧格式'})
    assert sse_text(raw) == ''


def test_non_json_and_non_data_lines_are_skipped():
    raw = ': keep-alive\n\ndata: not json\n\nevent: ping\n' + _sse({'type': 'chunk', 'content': 'ok'})
    assert [e['type'] for e in sse_events(raw)] == ['chunk']
    assert sse_text(raw) == 'ok'


def test_error_events_are_reported():
    raw = _sse({'type': 'session', 'session_id': 's1'}, {'type': 'error', 'error': '模型不可用'})
    assert sse_text(raw) == ''
    assert sse_errors(raw) == ['模型不可用']


@pytest.mark.asyncio
async def test_real_chat_stream_yields_the_reply(
    async_client: AsyncClient,
    auth_headers: dict,
    async_db: AsyncSession,
    test_user: User,
):
    """对真实的 /chat 流式接口，拼出的正文就是回复本身（不需要 LLM：回复来自 response 节点）"""
    agent = Agent(
        id=f"wf-agent-{uuid4().hex[:8]}",
        user_id=test_user.external_id,
        name="冒烟 Agent",
        description="",
        model_config={"model": "gpt-4o-mini", "temperature": 0.7},
        workflow_definition={
            "nodes": [
                {"id": "t1", "type": "trigger", "data": {"trigger_type": "message"}},
                {"id": "r1", "type": "response", "data": {"response": "流式回复内容"}},
            ],
            "edges": [{"source": "t1", "target": "r1"}],
        },
    )
    async_db.add(agent)
    await async_db.commit()

    response = await async_client.post(
        f"/api/v1/chat/{agent.id}",
        headers=auth_headers,
        json={"message": "你好", "stream": True},
    )

    assert response.status_code == 200
    assert sse_text(response.text) == "流式回复内容"
    assert sse_errors(response.text) == []
