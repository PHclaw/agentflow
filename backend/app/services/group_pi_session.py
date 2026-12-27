"""群成员的本地 Pi 会话。只续接已经落库的完整回复，不在工作区暴露会话文件。"""
import hashlib
import json
import logging
import shutil
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from app.core.config import settings
from app.core.paths import uploads_root
from app.services.pi_agent import resolve_sdk_model

logger = logging.getLogger(__name__)
MAX_TURNS = 12
MAX_BYTES = 8 * 1024 * 1024


def _key(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:32]


def _directory(group_id: str, agent_id: str | None = None) -> Path:
    root = uploads_root() / "group_pi" / _key(group_id)
    return root / _key(agent_id) if agent_id is not None else root


def purge(group_id: str, agent_id: str | None = None) -> None:
    with suppress(OSError):
        shutil.rmtree(_directory(group_id, agent_id))


def _model_key(agent) -> str:
    # 配置了自定义模型但 SDK 不可用时实际走 CLI。只取模型信息，不保存密钥。
    sdk = resolve_sdk_model(agent)
    effective = sdk[0] if sdk else [settings.PIAGENT_PROVIDER, settings.PIAGENT_MODEL]
    requested = agent.model_config.get("model") if isinstance(agent.model_config, dict) else None
    return _key(json.dumps([requested, effective], sort_keys=True))


def _fingerprint(path: Path) -> str | None:
    if not path.is_file() or path.stat().st_size >= MAX_BYTES:
        return None
    with path.open("rb") as stream:
        header = json.loads(stream.readline(65536))
        if not isinstance(header, dict) or header.get("type") != "session" or not header.get("id"):
            return None
        stream.seek(0)
        return hashlib.file_digest(stream, "sha256").hexdigest()


@dataclass
class GroupPiSession:
    file: Path
    model: str
    through_id: int = 0
    turns: int = 0
    saved: bool = False

    @classmethod
    def take(cls, group_id: str, agent) -> "GroupPiSession":
        directory = _directory(group_id, agent.id)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        model = _model_key(agent)
        fresh = cls(directory / f"{uuid4().hex}.jsonl", model)
        # 原子取走游标，并发请求不会同时写同一个 JSONL。中断后也不会续上半轮。
        lease = fresh.file.with_suffix(".tmp")
        previous = None
        try:
            (directory / "ready.json").replace(lease)
            state = json.loads(lease.read_text(encoding="utf-8"))
            previous = directory / f"{UUID(state['key']).hex}.jsonl"
            cursor, turns = state["through_id"], state["turns"]
            if (
                state["model"] == model
                and type(cursor) is int and cursor > 0
                and type(turns) is int and 0 < turns < MAX_TURNS
                and state["digest"] and state["digest"] == _fingerprint(previous)
            ):
                return cls(previous, model, cursor, turns)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            pass  # 首次进入、丢失或损坏时用有界群历史重新开始
        finally:
            with suppress(OSError):
                lease.unlink(missing_ok=True)
        if previous:
            with suppress(OSError):
                previous.unlink(missing_ok=True)
        return fresh

    def save(self, reply_id: int) -> None:
        """仅在 Pi 返回 done 且相应群消息提交成功后发布游标。"""
        temp = self.file.with_suffix(".tmp")
        try:
            digest = _fingerprint(self.file)
            if not digest or self.turns + 1 >= MAX_TURNS:
                return
            state = {
                "key": self.file.stem, "model": self.model, "through_id": reply_id,
                "turns": self.turns + 1, "digest": digest,
            }
            temp.write_text(json.dumps(state), encoding="utf-8")
            temp.replace(self.file.parent / "ready.json")
            self.saved = True
        except (OSError, ValueError):
            logger.warning("Pi 会话未保存，下轮重新建立", exc_info=True)
        finally:
            with suppress(OSError):
                temp.unlink(missing_ok=True)
            self.discard_unsaved()

    def discard_unsaved(self) -> None:
        if not self.saved:
            with suppress(OSError):
                self.file.unlink(missing_ok=True)
