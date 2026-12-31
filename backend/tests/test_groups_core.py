"""群聊核心回归：CRUD、成员越权、SSE 流程、文件隔离。"""
import json

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api import groups as groups_api
from app.api.auth import create_token
from app.core.database import Base, get_db
from app.main import app
from app.models.agent import Agent
from app.models.user import User
from app.services import group_files

GROUPS_URL = "/api/v1/groups"


@pytest.fixture
async def core_db(tmp_path):
    engine = create_async_engine(
        URL.create("sqlite+aiosqlite", database=str(tmp_path / "groups_core.db")),
        poolclass=NullPool,
        connect_args={"timeout": 10},
    )
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()


@pytest.fixture
async def core_client(core_db, monkeypatch):
    async def override_get_db():
        async with core_db() as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


def auth_headers(user_id):
    return {"Authorization": f"Bearer {create_token(user_id)}"}


async def make_user(session, email):
    user = User(email=email, password_hash="unused", is_active=True)
    session.add(user)
    await session.flush()
    return user.external_id


def make_agent(user_id, agent_id, name="测试助手"):
    return Agent(
        id=agent_id,
        user_id=user_id,
        name=name,
        description="负责测试对话和整理资料",
        workflow_definition={"nodes": [], "edges": []},
        model_config={},
        settings={},
        is_active=True,
    )


def parse_sse(text):
    events = []
    for line in text.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


class FakeRuntime:
    reply = "收到，这是群聊测试回复。"
    prompts = []

    def __init__(self, agent_id, db, user_id):
        self.agent_id = agent_id

    async def initialize(self):
        return None

    async def chat(self, prompt):
        type(self).prompts.append(prompt)
        return type(self).reply


async def seed_two_users(core_db):
    async with core_db() as session:
        user1 = await make_user(session, "group-owner@example.com")
        user2 = await make_user(session, "group-other@example.com")
        session.add_all([
            make_agent(user1, "agent-u1-a", "资料整理助手"),
            make_agent(user1, "agent-u1-b", "表格分析助手"),
            make_agent(user2, "agent-u2-a", "别人的助手"),
        ])
        await session.commit()
    return user1, user2


async def create_group(client, headers, name, agent_ids, **extra):
    payload = {"name": name, "agent_ids": agent_ids, "route_mode": "manual", **extra}
    return await client.post(GROUPS_URL, headers=headers, json=payload)


async def test_group_crud_and_member_authorization(core_client, core_db):
    user1, user2 = await seed_two_users(core_db)
    h1, h2 = auth_headers(user1), auth_headers(user2)

    created = await create_group(core_client, h1, "测试项目群", ["agent-u1-a"])
    assert created.status_code == 200
    group = created.json()
    group_id = group["id"]
    assert group["name"] == "测试项目群"
    assert group["route_mode"] == "manual"
    assert [m["id"] for m in group["members"]] == ["agent-u1-a"]

    # 不能拉别人的 Agent 建群
    denied = await create_group(core_client, h1, "越权群", ["agent-u2-a"])
    assert denied.status_code == 400
    assert "无权访问" in denied.json()["detail"]

    listed = await core_client.get(GROUPS_URL, headers=h1)
    assert listed.status_code == 200
    assert [(g["id"], g["member_count"]) for g in listed.json()["groups"]] == [
        (group_id, 1)
    ]

    detail = await core_client.get(f"{GROUPS_URL}/{group_id}", headers=h1)
    assert detail.status_code == 200
    assert [m["id"] for m in detail.json()["members"]] == ["agent-u1-a"]

    updated = await core_client.patch(
        f"{GROUPS_URL}/{group_id}",
        headers=h1,
        json={
            "name": "改名后的项目群",
            "route_mode": "auto",
            "settings": {"auto_recruit": False, "auto_recruit_limit": 5},
        },
    )
    assert updated.status_code == 200
    data = updated.json()
    assert data["name"] == "改名后的项目群"
    assert data["route_mode"] == "auto"
    assert data["settings"]["auto_recruit"] is False
    assert data["settings"]["auto_recruit_limit"] == 5

    denied_update = await core_client.patch(
        f"{GROUPS_URL}/{group_id}",
        headers=h1,
        json={"agent_ids": ["agent-u1-a", "agent-u2-a"]},
    )
    assert denied_update.status_code == 400

    expanded = await core_client.patch(
        f"{GROUPS_URL}/{group_id}",
        headers=h1,
        json={"agent_ids": ["agent-u1-a", "agent-u1-b"]},
    )
    assert expanded.status_code == 200
    assert [m["id"] for m in expanded.json()["members"]] == ["agent-u1-a", "agent-u1-b"]

    removed = await core_client.delete(
        f"{GROUPS_URL}/{group_id}/members/agent-u1-b", headers=h1
    )
    assert removed.status_code == 200
    assert [m["id"] for m in removed.json()["members"]] == ["agent-u1-a"]

    # 至少保留一个成员
    last_removed = await core_client.delete(
        f"{GROUPS_URL}/{group_id}/members/agent-u1-a", headers=h1
    )
    assert last_removed.status_code == 400

    # 群归属隔离
    other_get = await core_client.get(f"{GROUPS_URL}/{group_id}", headers=h2)
    assert other_get.status_code == 404
    other_list = await core_client.get(GROUPS_URL, headers=h2)
    assert other_list.status_code == 200
    assert other_list.json()["groups"] == []

    deleted = await core_client.delete(f"{GROUPS_URL}/{group_id}", headers=h1)
    assert deleted.status_code == 200
    gone = await core_client.get(f"{GROUPS_URL}/{group_id}", headers=h1)
    assert gone.status_code == 404


async def test_group_sse_flow_and_message_history(core_client, core_db, monkeypatch):
    user1, _ = await seed_two_users(core_db)
    headers = auth_headers(user1)
    created = await create_group(core_client, headers, "SSE 测试群", ["agent-u1-a"])
    group_id = created.json()["id"]

    FakeRuntime.prompts = []
    monkeypatch.setattr(groups_api, "IntegratedAgentRuntime", FakeRuntime)

    response = await core_client.post(
        f"{GROUPS_URL}/{group_id}/messages",
        headers=headers,
        json={"content": "请整理一份测试计划", "agent_id": "agent-u1-a"},
    )
    assert response.status_code == 200
    events = parse_sse(response.text)
    types = [event["type"] for event in events]
    assert types[:4] == ["routing", "route_decision", "system_message", "agent_start"]
    assert types[-2:] == ["agent_done", "done"]
    assert "agent_chunk" in types

    route = next(event for event in events if event["type"] == "route_decision")
    assert route["agent"] == "资料整理助手"
    assert route["reason"] == "由你直接指定"
    chunks = "".join(
        event["text"] for event in events if event["type"] == "agent_chunk"
    )
    # 群聊回复会自动带上 @发起人 前缀
    assert chunks.startswith("@")
    assert chunks.endswith(FakeRuntime.reply)
    done = next(event for event in events if event["type"] == "agent_done")
    assert done["content"] == chunks
    assert FakeRuntime.prompts and "请整理一份测试计划" in FakeRuntime.prompts[0]

    history = await core_client.get(
        f"{GROUPS_URL}/{group_id}/messages", headers=headers
    )
    assert history.status_code == 200
    messages = history.json()["messages"]
    assert [m["sender_type"] for m in messages] == ["user", "system", "agent"]
    assert messages[0]["content"] == "请整理一份测试计划"
    assert messages[-1]["content"] == chunks


async def test_group_pi_error_does_not_save_or_charge_reply(core_client, core_db, monkeypatch):
    from unittest.mock import AsyncMock

    user1, _ = await seed_two_users(core_db)
    headers = auth_headers(user1)
    created = await create_group(core_client, headers, "工作模式测试群", ["agent-u1-a"])
    url = f"{GROUPS_URL}/{created.json()['id']}/messages"

    async def failed_stream(**kwargs):
        yield {"type": "text", "content": "未完成"}
        yield {"type": "error", "content": "PiAgent 执行超时（60s）"}

    consume = AsyncMock()
    monkeypatch.setattr(groups_api, "consume_chat", consume)
    monkeypatch.setattr("app.services.pi_agent.pi_agent_runner.stream", failed_stream)
    response = await core_client.post(
        url, headers=headers,
        json={"content": "整理资料", "agent_id": "agent-u1-a", "execution_mode": "pi"},
    )
    assert response.status_code == 200
    events = parse_sse(response.text)
    assert [event["type"] for event in events if event["type"] in {"text", "error", "agent_done", "done"}] == [
        "text", "error", "done",
    ]
    assert "超时" in events[-2]["content"]
    assert events[-2]["agent_id"] == "agent-u1-a"
    consume.assert_not_awaited()

    history = await core_client.get(url, headers=headers)
    messages = history.json()["messages"]
    assert [m["sender_type"] for m in messages] == ["user", "system", "system"]
    assert messages[-1]["content"] == events[-2]["content"]


async def test_group_file_upload_download_and_cross_group_isolation(
    core_client, core_db, monkeypatch, tmp_path
):
    user1, user2 = await seed_two_users(core_db)
    h1, h2 = auth_headers(user1), auth_headers(user2)
    first = (await create_group(core_client, h1, "文件群一", ["agent-u1-a"])).json()
    second = (await create_group(core_client, h1, "文件群二", ["agent-u1-a"])).json()

    monkeypatch.setattr("app.core.config.settings.UPLOAD_DIR", str(tmp_path / "uploads"))

    uploaded = await core_client.post(
        f"{GROUPS_URL}/{first['id']}/files",
        headers=h1,
        files={"file": ("说明.txt", b"group file content", "text/plain")},
    )
    assert uploaded.status_code == 200
    stored_name = uploaded.json()["stored_name"]
    assert uploaded.json()["name"] == "说明.txt"

    downloaded = await core_client.get(
        f"{GROUPS_URL}/{first['id']}/files/{stored_name}", headers=h1
    )
    assert downloaded.status_code == 200
    assert downloaded.content == b"group file content"

    # 别的群 / 别的用户都不能读这个文件
    wrong_group = await core_client.get(
        f"{GROUPS_URL}/{second['id']}/files/{stored_name}", headers=h1
    )
    assert wrong_group.status_code == 404
    other_user = await core_client.get(
        f"{GROUPS_URL}/{first['id']}/files/{stored_name}", headers=h2
    )
    assert other_user.status_code == 404

    bad_ext = await core_client.post(
        f"{GROUPS_URL}/{first['id']}/files",
        headers=h1,
        files={"file": ("坏文件.exe", b"MZ", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    video_upload = await core_client.post(
        f"{GROUPS_URL}/{first['id']}/files",
        headers=h1,
        files={"file": ("reference.mp4", b"\x00\x00\x00\x18ftypmp42", "video/mp4")},
    )
    assert video_upload.status_code == 200
    assert video_upload.json()["stored_name"].endswith(".mp4")

    # 构造别的群的文件名引用：消息仍可发，但不会把别的群文件挂进附件
    monkeypatch.setattr(groups_api, "IntegratedAgentRuntime", FakeRuntime)
    sent = await core_client.post(
        f"{GROUPS_URL}/{second['id']}/messages",
        headers=h1,
        json={
            "content": "引用别的群的文件",
            "agent_id": "agent-u1-a",
            "file_names": [stored_name],
        },
    )
    assert sent.status_code == 200
    history = await core_client.get(
        f"{GROUPS_URL}/{second['id']}/messages", headers=h1
    )
    assert history.status_code == 200
    user_msg = next(
        m for m in history.json()["messages"] if m["sender_type"] == "user"
    )
    assert "files" not in (user_msg.get("meta") or {})


async def test_delete_group_only_removes_its_files(core_client, core_db, monkeypatch, tmp_path):
    monkeypatch.setattr("app.core.config.settings.UPLOAD_DIR", str(tmp_path))
    owner, _ = await seed_two_users(core_db)
    headers = auth_headers(owner)
    first = (await create_group(core_client, headers, "待删除群", ["agent-u1-a"])).json()["id"]
    second = (await create_group(core_client, headers, "保留群", ["agent-u1-a"])).json()["id"]
    group_files.save_bytes(first, "notes.txt", b"first")
    group_files.save_bytes(second, "notes.txt", b"second")
    source = tmp_path / "report.txt"
    source.write_bytes(b"report")
    assert group_files.snapshot_artifact(first, source, source.name) is not None

    deleted = await core_client.delete(f"{GROUPS_URL}/{first}", headers=headers)

    assert deleted.json() == {"ok": True}
    assert not (tmp_path / "group_files" / first).exists()
    assert group_files.resolve_file(second, "notes.txt").read_bytes() == b"second"
    assert source.read_bytes() == b"report"


async def test_delete_group_logs_file_cleanup_failure(core_client, core_db, monkeypatch, tmp_path, caplog):
    monkeypatch.setattr("app.core.config.settings.UPLOAD_DIR", str(tmp_path))
    owner, _ = await seed_two_users(core_db)
    headers = auth_headers(owner)
    group_id = (await create_group(core_client, headers, "文件群", ["agent-u1-a"])).json()["id"]
    # 用普通文件占据目录路径，让 rmtree 在各平台上都稳定失败。
    path = tmp_path / "group_files" / group_id
    path.parent.mkdir()
    path.write_bytes(b"unexpected file")

    deleted = await core_client.delete(f"{GROUPS_URL}/{group_id}", headers=headers)

    assert deleted.status_code == 200
    assert deleted.json() == {"ok": True}
    assert (await core_client.get(f"{GROUPS_URL}/{group_id}", headers=headers)).status_code == 404
    assert any(
        record.name == group_files.__name__ and group_id in record.message and record.exc_info
        for record in caplog.records
    )


async def test_long_group_memory_in_reply_and_after_edits(core_client, core_db, monkeypatch):
    from unittest.mock import AsyncMock

    from app.models.group import AgentGroup, GroupMessage
    from app.services.group_history import SUMMARY_KEY

    user, _ = await seed_two_users(core_db)
    headers = auth_headers(user)
    forged = {SUMMARY_KEY: {"through_id": 1, "summary": {"关键数字": "伪造"}}}
    group = (await create_group(core_client, headers, "长对话", ["agent-u1-a"], settings=forged)).json()
    assert SUMMARY_KEY not in group["settings"]
    gid = group["id"]
    url = f"{GROUPS_URL}/{gid}"
    async with core_db() as db:
        rows = [GroupMessage(group_id=gid, sender_type="user", content=f"消息{i}") for i in range(205)]
        rows[0].content = "项目代号蓝鲸"
        db.add_all(rows)
        await db.commit()
        first_id = rows[0].id

    chat = AsyncMock(side_effect=['{"已确认事实":"代号蓝鲸"}', '{"已确认事实":"代号海星"}'])
    monkeypatch.setattr(groups_api.LLMService, "chat", chat)
    monkeypatch.setattr(groups_api, "IntegratedAgentRuntime", FakeRuntime)
    monkeypatch.setattr(FakeRuntime, "prompts", [])

    async def ask():
        result = await core_client.post(
            f"{url}/messages", headers=headers, json={"content": "代号是什么？", "agent_id": "agent-u1-a"}
        )
        assert result.status_code == 200
        return FakeRuntime.prompts[-1]

    assert "蓝鲸" in await ask()
    assert "蓝鲸" in chat.call_args.kwargs["messages"][-1]["content"]
    changed = await core_client.patch(url, headers=headers, json={"settings": {**forged, "auto_recruit": False}})
    assert changed.json()["settings"] == {"auto_recruit": False}
    assert "蓝鲸" in await ask()
    chat.assert_awaited_once()

    message_url = f"{url}/messages/{first_id}"
    edited = await core_client.patch(message_url, headers=headers, json={"content": "项目代号海星"})
    assert edited.status_code == 200
    prompt = await ask()
    assert "海星" in prompt and "蓝鲸" not in prompt
    assert "蓝鲸" not in chat.call_args.kwargs["messages"][-1]["content"]
    assert (await core_client.delete(message_url, headers=headers)).status_code == 200
    async with core_db() as db:
        assert (await db.get(AgentGroup, gid)).settings == {"auto_recruit": False}


async def test_group_reply_receives_recent_history(core_client, core_db, monkeypatch):
    """群聊追问必须能看到前面的消息，而不是每条都当新话题。"""
    from sqlalchemy import select

    from app.models.subscription import PlanType, Subscription

    user1, _ = await seed_two_users(core_db)
    # 本用例要连发 17 条，免费版 5 条额度不够；这不是在测配额。
    async with core_db() as session:
        user = await session.scalar(select(User).where(User.external_id == user1))
        sub = await session.scalar(select(Subscription).where(Subscription.user_id == user.id))
        if sub is None:
            session.add(Subscription(user_id=user.id, plan=PlanType.PRO.value, status="active"))
        else:
            sub.plan = PlanType.PRO.value
            sub.messages_used = 0
        await session.commit()
    group = (
        await create_group(core_client, auth_headers(user1), "上下文群", ["agent-u1-a"])
    ).json()
    gid = group["id"]

    captured: list[str] = []

    class FakeRuntime:
        def __init__(self, agent_id, db, user_id):
            self.agent_id = agent_id

        async def initialize(self):
            return None

        async def chat(self, prompt):
            captured.append(prompt)
            return "收到"

    monkeypatch.setattr(groups_api, "IntegratedAgentRuntime", FakeRuntime)

    headers = auth_headers(user1)

    first = await core_client.post(
        f"{GROUPS_URL}/{gid}/messages",
        headers=headers,
        json={"content": "记住项目代号是蓝鲸", "agent_id": "agent-u1-a"},
    )
    assert first.status_code == 200

    # 中间隔 15 条普通消息：旧窗口只有 12 条时，第一条会被挤出去。
    for index in range(15):
        filler = await core_client.post(
            f"{GROUPS_URL}/{gid}/messages",
            headers=headers,
            json={"content": f"第 {index} 条补充消息，今天天气不错。", "agent_id": "agent-u1-a"},
        )
        assert filler.status_code == 200

    second = await core_client.post(
        f"{GROUPS_URL}/{gid}/messages",
        headers=headers,
        json={"content": "项目代号是什么？", "agent_id": "agent-u1-a"},
    )
    assert second.status_code == 200

    assert len(captured) == 17
    assert "本群最近的消息" in captured[-1]
    assert "记住项目代号是蓝鲸" in captured[-1]
    assert "项目代号是什么？" in captured[-1]


async def test_pi_followup_only_sends_unseen_group_history(core_client, core_db, monkeypatch, tmp_path):
    from unittest.mock import AsyncMock

    from app.services.pi_agent import pi_agent_runner

    monkeypatch.setattr(groups_api, "consume_chat", AsyncMock())
    monkeypatch.setenv("AGENTFLOW_UPLOADS_DIR", str(tmp_path))
    user, _ = await seed_two_users(core_db)
    headers = auth_headers(user)
    a, b = "agent-u1-a", "agent-u1-b"
    created = await create_group(core_client, headers, "接力群", [a, b])
    url = f"{GROUPS_URL}/{created.json()['id']}/messages"
    calls = []
    interrupted = False

    async def stream(*, session_file, message, agent_id, **kwargs):
        calls.append((session_file, message))
        if not session_file.exists():
            session_file.write_text('{"type":"session","id":"test"}\n', encoding="utf-8")
        if interrupted:
            yield {"type": "error", "content": "超时"}
            return
        yield {"type": "done", "content": f"处理完毕 {agent_id}"}

    monkeypatch.setattr(pi_agent_runner, "stream", stream)

    async def ask(agent_id, text):
        response = await core_client.post(
            url, headers=headers, json={"content": text, "agent_id": agent_id, "execution_mode": "pi"},
        )
        assert response.status_code == 200, response.text
        events = parse_sse(response.text)
        assert events[-2]["type"] == ("error" if interrupted else "agent_done"), events
        return events[0]["user_message_id"]

    first = await ask(a, "项目代号蓝鲸")
    await ask(a, "再补充一下")
    assert calls[0][0] == calls[1][0]
    assert "蓝鲸" not in calls[1][1] and "再补充一下" in calls[1][1]
    await ask(b, "新增预算信息")
    assert calls[2][0] != calls[0][0] and "蓝鲸" in calls[2][1]
    await ask(a, "继续整理")
    assert calls[3][0] == calls[0][0]
    assert "新增预算信息" in calls[3][1] and "蓝鲸" not in calls[3][1]

    changed = await core_client.patch(f"{url}/{first}", headers=headers, json={"content": "改叫海星"})
    assert changed.status_code == 200
    await ask(a, "再看一下")
    assert calls[4][0] != calls[3][0] and "海星" in calls[4][1] and "蓝鲸" not in calls[4][1]
    interrupted = True
    await ask(a, "模拟中断")
    interrupted = False
    await ask(a, "重试")
    assert calls[6][0] != calls[5][0] and "海星" in calls[6][1]


@pytest.mark.parametrize("protocol", ["NEXT", "HANDOFF"])
async def test_pi_routing_keeps_history_while_handoff_reuses_member(
    core_client, core_db, monkeypatch, tmp_path, protocol,
):
    from unittest.mock import AsyncMock

    from app.services.pi_agent import pi_agent_runner

    monkeypatch.setenv("AGENTFLOW_UPLOADS_DIR", str(tmp_path))
    user, _ = await seed_two_users(core_db)
    headers = auth_headers(user)
    a, b = "agent-u1-a", "agent-u1-b"
    group = await create_group(
        core_client, headers, "协作", [a, b], route_mode="auto", settings={"collaboration_mode": "chain"},
    )
    url = f"{GROUPS_URL}/{group.json()['id']}/messages"
    router = AsyncMock(return_value='{"assignee":"资料整理助手","reason":"整理","confidence":0.98}')
    monkeypatch.setattr("app.services.group_chat.LLMService.chat", router)
    calls = []

    async def stream(*, session_file, message, agent_id, **kwargs):
        calls.append((agent_id, session_file, message))
        if not session_file.exists():
            session_file.write_text('{"type":"session","id":"test"}\n', encoding="utf-8")
        content = "已完成" if agent_id == b else f"确认三项 [[{protocol}: 表格分析助手 | 复核]]"
        yield {"type": "done", "content": content}

    monkeypatch.setattr(pi_agent_runner, "stream", stream)
    await core_client.post(
        url, headers=headers, json={"content": "旧项目代号星河", "agent_id": b, "execution_mode": "pi"},
    )
    router.assert_not_awaited()
    result = await core_client.post(
        url, headers=headers, json={"content": "整理新记录", "execution_mode": "pi"},
    )
    assert any(e["type"] == "handoff" for e in parse_sse(result.text)), result.text
    assert "星河" in router.call_args.kwargs["messages"][0]["content"]
    assert [call[0] for call in calls] == [b, a, b]
    assert calls[2][1] == calls[0][1] != calls[1][1]
    assert "星河" in calls[1][2] and "星河" not in calls[2][2]
    assert "确认三项" in calls[2][2] and "整理新记录" in calls[2][2]


async def test_cancel_execution_records_system_message(core_client, core_db):
    """取消接口落一条系统消息，前端刷新能看到取消痕迹，且只限群成员。"""
    user1, user2 = await seed_two_users(core_db)
    group = (await create_group(core_client, auth_headers(user1), "取消群", ["agent-u1-a"])).json()
    gid = group["id"]

    async with core_db() as session:
        from app.services.group_chat import save_message

        user_msg = await save_message(session, gid, "user", "帮我生成视频", sender_name="PH")
        await session.commit()
        user_msg_id = user_msg.id

    resp = await core_client.post(
        f"{GROUPS_URL}/{gid}/cancel",
        headers=auth_headers(user1),
        json={"reply_to": user_msg_id},
    )
    assert resp.status_code == 200
    assert resp.json()["ok"] is True

    # 非群成员不能写取消消息
    forbidden = await core_client.post(
        f"{GROUPS_URL}/{gid}/cancel",
        headers=auth_headers(user2),
        json={"reply_to": user_msg_id},
    )
    assert forbidden.status_code == 404

    async with core_db() as session:
        from sqlalchemy import select

        from app.models.group import GroupMessage

        rows = (
            await session.scalars(
                select(GroupMessage).where(
                    GroupMessage.group_id == gid,
                    GroupMessage.sender_type == "system",
                )
            )
        ).all()
        assert len(rows) == 1
        assert "已取消本次执行" in rows[0].content
        assert (rows[0].meta or {}).get("cancelled") is True
        assert (rows[0].meta or {}).get("reply_to") == user_msg_id
