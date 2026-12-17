"""自动补人的账号级复用与清理回归测试。"""
import json

import pytest
from sqlalchemy import select, update
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.groups import _other_group_ids_containing_agent
from app.core.database import Base
from app.models.agent import Agent
from app.models.group import AgentGroup
from app.services import group_recruit
from app.services.group_recruit import recruit_member


class FakeLLM:
    """固定返回同名角色，模拟模型反复想招「市场分析专员」。"""

    def __init__(self, *args, **kwargs):
        pass

    async def chat(self, messages, temperature=0.3, max_tokens=300):
        return json.dumps({
            "name": "市场分析专员",
            "description": "擅长竞品分析与客户画像，不负责技术实现与合规审查。",
        }, ensure_ascii=False)


@pytest.fixture
async def recruit_db(tmp_path):
    engine = create_async_engine(
        URL.create("sqlite+aiosqlite", database=str(tmp_path / "recruit.db")),
        poolclass=NullPool,
    )
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()


def _group(name="测试群"):
    return AgentGroup(user_id="user-1", name=name, agent_ids=[], route_mode="auto")


def _agent(name, auto_created=False):
    return Agent(
        user_id="user-1",
        name=name,
        description=f"{name}的描述",
        workflow_definition={"nodes": [], "edges": []},
        model_config={},
        settings={"auto_created": True} if auto_created else None,
    )


async def test_recruit_reuses_auto_created_agent_from_another_group(recruit_db, monkeypatch):
    monkeypatch.setattr(group_recruit, "LLMService", FakeLLM)
    async with recruit_db() as db:
        reusable = _agent("市场分析专员", auto_created=True)
        manual = _agent("办公助手")
        db.add_all([reusable, manual])
        await db.commit()

        group = _group()
        db.add(group)
        await db.commit()

        picked, _note = await recruit_member(
            db, group, "做一份竞品分析", [manual], "user-1"
        )

        assert picked is not None
        assert picked.id == reusable.id
        assert picked.name == "市场分析专员"
        all_agents = (await db.execute(select(Agent))).scalars().all()
        assert len(all_agents) == 2


async def test_recruit_creates_new_agent_when_no_reusable_auto_agent(recruit_db, monkeypatch):
    monkeypatch.setattr(group_recruit, "LLMService", FakeLLM)
    async with recruit_db() as db:
        manual = _agent("办公助手")
        db.add(manual)
        group = _group()
        db.add(group)
        await db.commit()

        picked, _note = await recruit_member(
            db, group, "做一份竞品分析", [manual], "user-1"
        )

        assert picked is not None
        assert picked.name == "市场分析专员"
        assert (picked.settings or {}).get("auto_created") is True
        all_agents = (await db.execute(select(Agent))).scalars().all()
        assert len(all_agents) == 2


async def test_recruit_does_not_reuse_manual_agent(recruit_db, monkeypatch):
    monkeypatch.setattr(group_recruit, "LLMService", FakeLLM)
    async with recruit_db() as db:
        manual_same_name = _agent("市场分析专员", auto_created=False)
        db.add(manual_same_name)
        group = _group()
        db.add(group)
        await db.commit()

        picked, _note = await recruit_member(
            db, group, "做一份竞品分析", [], "user-1"
        )

        assert picked is not None
        assert picked.id != manual_same_name.id
        assert picked.name == "市场分析专员2"


async def test_other_group_lookup_excludes_current_group(recruit_db):
    async with recruit_db() as db:
        agent = _agent("市场分析专员", auto_created=True)
        first = _group("群一")
        second = _group("群二")
        db.add_all([agent, first, second])
        await db.commit()
        await db.execute(
            update(AgentGroup).where(AgentGroup.id == first.id).values(agent_ids=[agent.id])
        )
        await db.execute(
            update(AgentGroup).where(AgentGroup.id == second.id).values(agent_ids=[agent.id])
        )
        await db.commit()

        used = await _other_group_ids_containing_agent(
            db, "user-1", agent.id, exclude_group_id=first.id
        )

        assert used == {second.id}
