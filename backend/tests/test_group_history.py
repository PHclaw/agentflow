"""群聊长历史回归，模型调用全部离线模拟。"""

from unittest.mock import AsyncMock

import pytest
from sqlalchemy import update

from app.models.group import AgentGroup, GroupMessage
from app.services import group_history as history


def messages(group, start, stop):
    return [GroupMessage(group_id=group.id, sender_type="user", content=f"记录{i:03}") for i in range(start, stop)]


@pytest.fixture
async def group(async_db):
    group = AgentGroup(name="项目群", user_id="owner", settings={"auto_recruit": False})
    async_db.add(group)
    await async_db.flush()
    return group


@pytest.fixture
def chat(monkeypatch):
    mock = AsyncMock(return_value='{"关键数字":"预算 37 万","任务结论":"采用蓝鲸方案"}')
    monkeypatch.setattr(history.LLMService, "chat", mock)
    return mock


async def test_incremental_history(async_db, group, chat):
    rows = messages(group, 0, 211)
    rows[0].content = "采用蓝鲸方案，预算 37 万"
    rows[1].is_revoked = True
    async_db.add_all(rows)
    async_db.add(GroupMessage(group_id="elsewhere", sender_type="user", content="隔壁群"))
    await async_db.commit()

    prompt = await history.build_group_history(async_db, group.id, exclude_message_id=rows[-1].id)
    await async_db.commit()
    request = chat.call_args.kwargs["messages"][-1]["content"]
    assert "蓝鲸" in request and "记录109" in request
    assert "记录001" not in request and "记录110" not in request
    assert "预算 37 万" in prompt and "记录210" not in prompt and "隔壁群" not in prompt
    assert prompt.index("蓝鲸") < prompt.index("记录110") < prompt.index("记录209")
    assert group.settings[history.SUMMARY_KEY]["through_id"] == rows[109].id
    assert group.settings["auto_recruit"] is False

    # 滑出一条消息时先带上原文，不重复调用模型。
    pending = await history.build_group_history(async_db, group.id)
    assert "记录110" in pending and "蓝鲸" in pending
    chat.assert_awaited_once()

    async_db.add_all(messages(group, 211, 230))
    await async_db.flush()
    await history.build_group_history(async_db, group.id)
    assert chat.await_count == 2
    request = chat.call_args.kwargs["messages"][-1]["content"]
    assert "预算 37 万" in request and "记录110" in request and "记录129" in request
    assert "记录109" not in request and "记录130" not in request


@pytest.mark.parametrize("bad", [TimeoutError(), "not JSON", "[]", "{}", '{"关键数字":"' + "a" * 2100 + '"}'])
async def test_failed_update_keeps_recent_and_backs_off(async_db, group, chat, bad):
    async_db.add_all(messages(group, 0, 120))
    await async_db.flush()
    if isinstance(bad, Exception):
        chat.side_effect = bad
    else:
        chat.return_value = bad
    for _ in range(2):
        prompt = await history.build_group_history(async_db, group.id)
        assert "记录119" in prompt and "早期摘要" not in prompt
        assert group.settings[history.SUMMARY_KEY]["through_id"] == 0
    chat.assert_awaited_once()


async def test_broken_cache_is_discarded(async_db, group, chat):
    group.settings = {history.SUMMARY_KEY: {"through_id": "broken", "summary": ["无效"]}}
    async_db.add_all(messages(group, 0, 120))
    await async_db.flush()
    prompt = await history.build_group_history(async_db, group.id)
    assert "记录119" in prompt and "无效" not in prompt
    assert history.SUMMARY_KEY not in group.settings
    chat.assert_not_awaited()


async def test_concurrent_change_discards_inflight_summary(async_db, group, chat):
    async_db.add_all(messages(group, 0, 120))
    await async_db.flush()

    async def change_during_summary(**kwargs):
        await async_db.execute(
            update(AgentGroup)
            .where(AgentGroup.id == group.id)
            .values(settings={"auto_recruit": True})
            .execution_options(synchronize_session=False)
        )
        return '{"任务结论":"已过期"}'

    chat.side_effect = change_during_summary
    prompt = await history.build_group_history(async_db, group.id)
    assert "记录119" in prompt and "已过期" not in prompt
    assert group.settings == {"auto_recruit": True}


async def test_character_limit_keeps_newest_and_bounds_catchup(async_db, group, chat):
    rows = messages(group, 0, 80)
    for row in rows:
        row.content += "长" * 1400
    async_db.add_all(rows)
    await async_db.flush()
    prompt = await history.build_group_history(async_db, group.id)
    assert "记录079" in prompt and "记录000" not in prompt
    assert len(prompt) < history.GROUP_HISTORY_MAX_CHARS + history.SUMMARY_MAX_CHARS
    batch = chat.call_args.kwargs["messages"][-1]["content"].split("新增消息：\n")[1]
    assert "记录000" in batch and len(batch) <= history.MAX_BATCH_CHARS
    assert group.settings[history.SUMMARY_KEY]["through_id"] < rows[30].id
    chat.assert_awaited_once()
