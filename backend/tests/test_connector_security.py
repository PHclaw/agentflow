"""ERP connector URL / SQLite path validation tests."""
from types import SimpleNamespace

import pytest

from app.core.config import settings
from app.services.connectors import erp


def _cfg(**overrides):
    defaults = {
        "db_type": "sqlite",
        "host": None,
        "port": None,
        "database": "/data/agentflow.db",
        "user": None,
        "password_enc": "",
        "dsn_override": None,
        "connect_timeout": 10,
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_sqlite_connector_disabled_by_default(monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_SQLITE_CONNECTORS", False)
    with pytest.raises(erp.ConnectorError):
        erp.build_url(_cfg(db_type="sqlite", database="/data/agentflow.db"))


def test_sqlite_dsn_override_disabled_by_default(monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_SQLITE_CONNECTORS", False)
    with pytest.raises(erp.ConnectorError):
        erp.build_url(_cfg(dsn_override="sqlite+aiosqlite:////data/agentflow.db"))


def test_sqlite_platform_database_rejected_even_when_enabled(monkeypatch, tmp_path):
    app_db = tmp_path / "agentflow.db"
    monkeypatch.setattr(settings, "ALLOW_SQLITE_CONNECTORS", True)
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{app_db}")

    with pytest.raises(erp.ConnectorError):
        erp.build_url(_cfg(db_type="sqlite", database=str(app_db)))
    with pytest.raises(erp.ConnectorError):
        erp.build_url(_cfg(dsn_override=f"sqlite+aiosqlite:///{app_db}"))


def test_dsn_override_rejects_unsupported_scheme():
    with pytest.raises(erp.ConnectorError):
        erp.build_url(_cfg(dsn_override="mysql+aiomysql://user:secret@db.example/erp"))


def test_connect_args_enforces_read_only_for_postgres_dsn_override():
    url = erp.build_url(
        _cfg(db_type="sqlite", dsn_override="postgresql+asyncpg://user:secret@db.example/erp")
    )
    args = erp._connect_args(_cfg(db_type="sqlite"), url)
    assert args["server_settings"]["default_transaction_read_only"] == "true"
