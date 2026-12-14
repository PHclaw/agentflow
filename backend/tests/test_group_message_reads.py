import asyncio
from collections import Counter
from datetime import datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.auth import create_token
from app.core.database import Base, get_db
from app.main import app
from app.models.group import AgentGroup, GroupMessage, MessageRead
from app.models.user import User

REQUEST_COUNT = 20
GROUPS_URL = "/api/v1/groups"


@pytest.fixture
async def read_db(tmp_path):
    engine = create_async_engine(
        URL.create("sqlite+aiosqlite", database=str(tmp_path / "group_reads.db")),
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
async def read_client(read_db, monkeypatch):
    async def override_get_db():
        async with read_db() as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    # Capture the HTTP response from the real ASGI exception handler if a write fails.
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def make_user(session, email):
    user = User(email=email, password_hash="unused", is_active=True)
    session.add(user)
    await session.flush()
    return user.external_id


async def seed_group(read_db, message_count):
    async with read_db() as session:
        user_id = await make_user(session, "reader@example.com")
        group = AgentGroup(user_id=user_id, name="Read receipts")
        session.add(group)
        await session.flush()
        messages = [
            GroupMessage(group_id=group.id, sender_type="user", content=f"Message {number}")
            for number in range(message_count)
        ]
        session.add_all(messages)
        await session.commit()
        return group.id, user_id, [message.id for message in messages]


def auth_headers(user_id):
    return {"Authorization": f"Bearer {create_token(user_id)}"}


def read_url(group_id, message_id=None):
    group_url = f"{GROUPS_URL}/{group_id}"
    if message_id is None:
        return f"{group_url}/read-all"
    return f"{group_url}/messages/{message_id}/read"


async def receipts(read_db):
    async with read_db() as session:
        return (await session.scalars(select(MessageRead).order_by(MessageRead.message_id))).all()


@pytest.mark.parametrize(
    ("mode", "message_count"),
    [("single", 1), ("all", 3), ("mixed", 1)],
)
async def test_concurrent_reads(read_client, read_db, caplog, mode, message_count):
    group_id, user_id, message_ids = await seed_group(read_db, message_count)
    single_url = read_url(group_id, message_ids[0])
    all_url = read_url(group_id)
    urls = {
        "single": [single_url] * REQUEST_COUNT,
        "all": [all_url] * REQUEST_COUNT,
        "mixed": [single_url, all_url] * (REQUEST_COUNT // 2),
    }[mode]
    headers = auth_headers(user_id)
    responses = await asyncio.gather(*(read_client.post(url, headers=headers) for url in urls))

    statuses = Counter(response.status_code for response in responses)
    assert statuses == {200: REQUEST_COUNT}
    for url, response in zip(urls, responses, strict=True):
        expected = {"ok": True, "count": message_count} if url == all_url else {"ok": True}
        assert response.json() == expected
    assert "IntegrityError" not in caplog.text
    assert [(row.message_id, row.user_id) for row in await receipts(read_db)] == [
        (message_id, user_id) for message_id in message_ids
    ]


async def test_repeated_read_preserves_timestamp(read_client, read_db):
    group_id, user_id, (message_id,) = await seed_group(read_db, 1)
    headers = auth_headers(user_id)
    url = read_url(group_id, message_id)
    response = await read_client.post(url, headers=headers)
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    first, = await receipts(read_db)
    assert first.read_at is not None

    for _ in range(3):
        response = await read_client.post(url, headers=headers)
        assert response.status_code == 200
        assert response.json() == {"ok": True}

    row, = await receipts(read_db)
    assert (row.id, row.message_id, row.user_id, row.read_at) == (
        first.id, message_id, user_id, first.read_at
    )


async def test_read_all_preserves_existing_receipt(read_client, read_db):
    group_id, user_id, message_ids = await seed_group(read_db, 3)
    old_timestamp = datetime(2020, 1, 1)
    async with read_db() as session:
        existing = MessageRead(
            group_id=group_id, message_id=message_ids[1], user_id=user_id, read_at=old_timestamp,
        )
        session.add(existing)
        await session.commit()

    response = await read_client.post(read_url(group_id), headers=auth_headers(user_id))

    assert response.status_code == 200
    assert response.json() == {"ok": True, "count": 3}
    rows = await receipts(read_db)
    assert [(row.message_id, row.user_id) for row in rows] == [
        (message_id, user_id) for message_id in message_ids
    ]
    assert (rows[1].id, rows[1].read_at) == (existing.id, old_timestamp)


async def test_read_receipts_are_isolated_by_user(read_client, read_db):
    group_id, first_user, (message_id,) = await seed_group(read_db, 1)
    url = read_url(group_id, message_id)
    response = await read_client.post(url, headers=auth_headers(first_user))
    assert response.status_code == 200

    # Group access is owner-only. Change the owner so both requests are authorized in turn.
    async with read_db() as session:
        second_user = await make_user(session, "other-reader@example.com")
        group = await session.get(AgentGroup, group_id)
        group.user_id = second_user
        await session.commit()

    response = await read_client.post(url, headers=auth_headers(second_user))
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert Counter((row.message_id, row.user_id) for row in await receipts(read_db)) == {
        (message_id, first_user): 1,
        (message_id, second_user): 1,
    }


@pytest.mark.parametrize("message_count", [0, 1100], ids=["empty", "large"])
async def test_read_all_returns_group_message_count(read_client, read_db, message_count):
    group_id, user_id, message_ids = await seed_group(read_db, message_count)

    response = await read_client.post(read_url(group_id), headers=auth_headers(user_id))

    assert response.status_code == 200
    assert response.json() == {"ok": True, "count": message_count}
    assert [(row.message_id, row.user_id) for row in await receipts(read_db)] == [
        (message_id, user_id) for message_id in message_ids
    ]


@pytest.mark.parametrize("message_id", [1, None], ids=["read", "read-all"])
async def test_read_requires_group_access(read_client, read_db, message_id):
    group_id, user_id, _ = await seed_group(read_db, 1)
    async with read_db() as session:
        other_user = await make_user(session, "outsider@example.com")
        await session.commit()

    for gid, reader in [("missing-group", user_id), (group_id, other_user)]:
        url = read_url(gid, message_id)
        response = await read_client.post(url, headers=auth_headers(reader))
        assert response.status_code == 404
        assert response.json() == {"detail": "群聊不存在", "path": url}
    assert (await read_client.post(read_url(group_id, message_id))).status_code == 401
    assert await receipts(read_db) == []
