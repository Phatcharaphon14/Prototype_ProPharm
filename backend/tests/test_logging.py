import logging

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_request_log_line_and_request_id_header(caplog):
    with caplog.at_level(logging.INFO, logger="app"):
        # logger "app" has propagate=False; attach caplog's handler directly
        logging.getLogger("app").addHandler(caplog.handler)
        try:
            r = client.get("/api/modes", headers={"X-Request-ID": "abc12345"})
        finally:
            logging.getLogger("app").removeHandler(caplog.handler)
    assert r.status_code == 200 and r.headers["X-Request-ID"] == "abc12345"
    assert any("GET /api/modes 200" in m for m in caplog.messages)


def test_client_errors_are_logged_as_warnings(caplog):
    logging.getLogger("app").addHandler(caplog.handler)
    try:
        with caplog.at_level(logging.INFO, logger="app"):
            r = client.get("/api/members/NOPE")
    finally:
        logging.getLogger("app").removeHandler(caplog.handler)
    assert r.status_code == 404 and r.headers.get("X-Request-ID")
    warnings = [x for x in caplog.records if x.levelno == logging.WARNING]
    assert any("404" in x.getMessage() for x in warnings)


def test_unhandled_error_returns_json_500_with_request_id(monkeypatch):
    from app.routers import members

    def boom(*_a, **_k):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(members.repo, "list_members", boom)
    r = TestClient(app, raise_server_exceptions=False).get("/api/members")
    assert r.status_code == 500
    body = r.json()
    assert body["detail"] == "Internal server error" and body["request_id"] == r.headers["X-Request-ID"]
