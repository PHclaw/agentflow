"""时间工具。

数据库列声明是 ``DateTime``（naive），SQLite 存进去再取回来会丢偏移量。
统一用本模块的 ``utcnow()`` 生成 naive UTC，避免 Python 3.12+ 的旧 UTC
接口废弃警告，同时保持现有 DB 语义不变。
"""
from datetime import datetime, timezone


def utcnow() -> datetime:
    """当前 UTC 时间，去掉 tzinfo 以匹配 ``DateTime`` 列。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)
