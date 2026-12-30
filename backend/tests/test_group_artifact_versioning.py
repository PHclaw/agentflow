"""工作模式产物版本化（#170）：同名产物快照为独立群文件，旧消息可补发原件。"""
from types import SimpleNamespace

import pytest

from app.api import groups as groups_api
from app.core.config import settings
from app.services import group_files


def test_snapshot_artifact_versions_same_name(tmp_path, monkeypatch):
    """同名两次生成各存一份，第一版内容不被第二版覆盖。"""
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    group_id = "g-version"
    src = tmp_path / "workspace" / "报价单.xlsx"
    src.parent.mkdir(parents=True)

    src.write_bytes(b"v1-prices")
    first = group_files.snapshot_artifact(group_id, src, "报价单.xlsx")
    src.write_bytes(b"v2-prices")
    second = group_files.snapshot_artifact(group_id, src, "报价单.xlsx")

    assert first is not None and second is not None
    assert first["stored_name"] != second["stored_name"]
    assert first["url"] != second["url"]
    assert (group_files.resolve_file(group_id, first["stored_name"])).read_bytes() == b"v1-prices"
    assert (group_files.resolve_file(group_id, second["stored_name"])).read_bytes() == b"v2-prices"


def test_snapshot_artifact_returns_none_on_oversize(tmp_path, monkeypatch):
    """超过单文件上限时返回 None，由调用方回退到原工作区路径。"""
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    src = tmp_path / "big.mp4"
    src.write_bytes(b"x" * (group_files.MAX_FILE_BYTES + 1))

    assert group_files.snapshot_artifact("g-big", src, "big.mp4") is None


def test_snapshot_artifact_returns_none_on_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    assert group_files.snapshot_artifact("g-miss", tmp_path / "none.xlsx", "none.xlsx") is None


def test_snapshot_agent_artifacts_preserves_fields_and_falls_back(tmp_path, monkeypatch):
    """快照保留 PiArtifact 字段并替换 url；单个失败回退原条目，不抛异常。"""
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    agent_id = "agent-v1"
    ws = group_files.uploads_root() / "pi_workspace" / agent_id
    ws.mkdir(parents=True)
    (ws / "报价单.xlsx").write_bytes(b"v1")

    # 直接把 pi_agent_workspace 指到测试工作区
    monkeypatch.setattr("app.core.paths.pi_agent_workspace", lambda aid: ws)
    artifacts = [
        {
            "name": "报价单.xlsx",
            "path": "报价单.xlsx",
            "size": 3,
            "modified": 1.0,
            "url": f"/api/v1/pi/{agent_id}/files/报价单.xlsx",
        },
        # 工作区里不存在的文件 → 回退原条目
        {
            "name": "缺失.xlsx",
            "path": "缺失.xlsx",
            "size": 0,
            "modified": 1.0,
            "url": f"/api/v1/pi/{agent_id}/files/缺失.xlsx",
        },
    ]

    out = groups_api._snapshot_agent_artifacts("g-snap", agent_id, artifacts)

    assert out[0]["stored_name"] == "报价单.xlsx"
    assert out[0]["url"] == "/api/v1/groups/g-snap/files/报价单.xlsx"
    assert out[0]["modified"] == 1.0  # 保留 PiArtifact 字段
    assert (group_files.resolve_file("g-snap", out[0]["stored_name"])).read_bytes() == b"v1"
    assert out[1] == artifacts[1]  # 失败回退
