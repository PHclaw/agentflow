"""群成员的 Pi 会话独立、失效、轮换与并发取用。"""
from types import SimpleNamespace

import pytest

from app.services import group_pi_session as sessions
from app.services.group_pi_session import GroupPiSession


@pytest.fixture
def member(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTFLOW_UPLOADS_DIR", str(tmp_path))
    monkeypatch.setattr(sessions, "resolve_sdk_model", lambda agent: None)
    return SimpleNamespace(id="a", model_config={})


def complete(session, cursor):
    if not session.file.exists():
        session.file.write_text('{"type":"session","id":"test"}\n', encoding="utf-8")
    session.save(cursor)


def test_group_member_and_active_model_define_session(member, monkeypatch):
    original = GroupPiSession.take("group", member)
    complete(original, 31)
    assert GroupPiSession.take("other", member).file != original.file
    other = SimpleNamespace(id="b", model_config={})
    assert GroupPiSession.take("group", other).file != original.file
    second = GroupPiSession.take("group", member)
    assert second.file == original.file and second.through_id == 31
    complete(second, 42)

    member.model_config["model"] = "custom"
    changed = GroupPiSession.take("group", member)
    assert changed.file != original.file and not changed.through_id and not original.file.exists()
    complete(changed, 53)
    monkeypatch.setattr(sessions, "resolve_sdk_model", lambda agent: ({"id": "custom"}, "secret"))
    assert GroupPiSession.take("group", member).file != changed.file


@pytest.mark.parametrize("failure", ["deleted", "corrupt", "oversize", "expired", "metadata"])
def test_unusable_session_is_rebuilt(member, monkeypatch, failure):
    old = GroupPiSession.take("group", member)
    complete(old, 11)
    if failure == "deleted":
        old.file.unlink()
    elif failure == "corrupt":
        old.file.write_text("invalid", encoding="utf-8")
    elif failure == "oversize":
        monkeypatch.setattr(sessions, "MAX_BYTES", 4)
    elif failure == "expired":
        monkeypatch.setattr(sessions, "MAX_TURNS", 1)
    else:
        (old.file.parent / "ready.json").write_text("invalid", encoding="utf-8")
    fresh = GroupPiSession.take("group", member)
    assert fresh.file != old.file and not fresh.through_id and not fresh.turns


def test_inflight_turn_cannot_be_opened_twice(member):
    first = GroupPiSession.take("g", member)
    complete(first, 1)
    active = GroupPiSession.take("g", member)
    concurrent = GroupPiSession.take("g", member)
    assert active.file == first.file
    assert concurrent.file != active.file and not concurrent.through_id
    active.discard_unsaved()
    assert not active.file.exists()
    complete(concurrent, 2)
    sessions.purge("g", member.id)
    assert not concurrent.file.exists()
