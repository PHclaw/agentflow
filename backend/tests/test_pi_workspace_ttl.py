"""#174：PiAgent 工作区中间产物与临时残留文件 TTL 兜底清理测试。"""
from __future__ import annotations

import os
import time
from pathlib import Path

from app.celery_app import celery_app


class TestCleanupStalePiWorkspaces:
    def test_cleans_expired_intermediates_and_preserves_uploads_and_recent(self, tmp_path):
        from app.services.pi_agent import cleanup_stale_pi_workspaces

        ws_root = tmp_path / "pi_workspace"
        agent_ws = ws_root / "agent_old"
        old_frames = agent_ws / "frames"
        old_build = agent_ws / "build"
        recent_frames = ws_root / "agent_recent" / "frames"
        active_frames = ws_root / "agent_active" / "frames"

        for d in (old_frames, old_build, recent_frames, active_frames):
            d.mkdir(parents=True)

        old_png = old_frames / "frame_001.png"
        old_png.write_bytes(b"png")
        old_tmp = agent_ws / "stale.tmp"
        old_tmp.write_text("temp", encoding="utf-8")
        old_upload = agent_ws / "user_doc.pdf"
        old_upload.write_bytes(b"pdf")
        old_final = agent_ws / "final_video.mp4"
        old_final.write_bytes(b"mp4")
        recent_png = recent_frames / "frame_002.png"
        recent_png.write_bytes(b"png")
        active_png = active_frames / "frame_003.png"
        active_png.write_bytes(b"png")

        now = time.time()
        expired_ts = now - 10 * 86400
        recent_ts = now - 2 * 86400

        for p in (old_png, old_frames, old_build, old_tmp, old_upload, old_final, active_png, active_frames):
            os.utime(p, (expired_ts, expired_ts))
        for p in (recent_png, recent_frames):
            os.utime(p, (recent_ts, recent_ts))

        stats = cleanup_stale_pi_workspaces(
            ws_root,
            ttl_days=7,
            active_agent_ids={"agent_active"},
            now=now,
        )

        assert stats["removed_files"] >= 2
        assert not old_png.exists()
        assert not old_tmp.exists()
        assert old_upload.exists()
        assert old_final.exists()
        assert recent_png.exists()
        assert active_png.exists()

    def test_cleanup_continues_on_oserror(self, tmp_path, monkeypatch):
        from app.services.pi_agent import cleanup_stale_pi_workspaces

        ws_root = tmp_path / "pi_workspace"
        frames = ws_root / "agent_err" / "frames"
        frames.mkdir(parents=True)
        locked = frames / "locked.png"
        ok_file = frames / "removable.png"
        locked.write_bytes(b"1")
        ok_file.write_bytes(b"2")

        now = time.time()
        expired_ts = now - 10 * 86400
        for p in (locked, ok_file, frames):
            os.utime(p, (expired_ts, expired_ts))

        orig_unlink = Path.unlink

        def flaky_unlink(self, *args, **kwargs):
            if self.name == "locked.png":
                raise PermissionError("file in use")
            return orig_unlink(self, *args, **kwargs)

        monkeypatch.setattr(Path, "unlink", flaky_unlink)
        stats = cleanup_stale_pi_workspaces(ws_root, ttl_days=7, now=now)

        assert stats["errors"] >= 1
        assert stats["removed_files"] >= 1
        assert locked.exists()
        assert not ok_file.exists()

    def test_celery_beat_schedule_registers_pi_workspace_ttl_task(self):
        assert "cleanup-pi-workspace-ttl" in celery_app.conf.beat_schedule
        assert (
            celery_app.conf.beat_schedule["cleanup-pi-workspace-ttl"]["task"]
            == "app.celery_app.cleanup_pi_workspace_ttl"
        )
