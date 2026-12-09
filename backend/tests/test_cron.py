from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.services import cw as cw_service

client = TestClient(app)


def test_cron_rejected_without_secret_configured(monkeypatch):
    monkeypatch.delenv("CRON_SECRET", raising=False)
    assert client.get("/api/cw/cron").status_code == 401
    assert client.get("/api/cw/cron", headers={"Authorization": "Bearer "}).status_code == 401


def test_cron_rejected_with_wrong_secret(monkeypatch):
    monkeypatch.setenv("CRON_SECRET", "s3cret")
    assert client.get("/api/cw/cron").status_code == 401
    assert client.get("/api/cw/cron", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_cron_runs_sync_with_correct_secret(monkeypatch):
    calls = []
    monkeypatch.setenv("CRON_SECRET", "s3cret")
    monkeypatch.setattr(cw_service, "cw_configured", lambda: True)
    monkeypatch.setattr(cw_service, "CwClient", lambda: type("C", (), {"close": lambda self: None})())
    monkeypatch.setattr(cw_service.cw_sync, "run_sync", lambda client, session, limit=None: (calls.append(limit), SimpleNamespace(stats="{}"))[1])
    r = client.get("/api/cw/cron", headers={"Authorization": "Bearer s3cret"})
    assert r.status_code == 200 and r.json() == {"synced": True} and calls == [None]
