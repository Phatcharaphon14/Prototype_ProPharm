"""Option 1 weights can be adjusted per request (w_expiry = % for expiry, the rest goes to profit/price)."""
from datetime import date, timedelta

import pytest

from app import recommendation as logic


def _p(pid, price, cost, days, form="solid"):
    return {
        "id": pid, "brand": pid, "price": price, "cost": cost, "stock": 5, "unit": "แผง",
        "exp_days": days, "expiry_date": date.today() + timedelta(days=days), "returnable": True,
        "form_group": form, "strength": "-", "ingredient_id": "x",
    }


ING = {"id": "x", "name_en": "X", "groups": [], "class_id": None}


def test_resolve_mode_splits_weights():
    m = logic.resolve_mode("profit", 40)
    assert (m["w_margin"], m["w_expiry"], m["w_price"]) == (0.6, 0.4, 0.0) and m["custom"]
    m = logic.resolve_mode("lowcost", 40)
    assert (m["w_margin"], m["w_expiry"], m["w_price"]) == (0.0, 0.4, 0.6)
    m = logic.resolve_mode("clearance", 100)
    assert (m["w_margin"], m["w_expiry"]) == (0.0, 1.0)


def test_resolve_mode_defaults_and_direct_modes_unchanged():
    assert logic.resolve_mode("profit") == logic.MODES["profit"]
    assert logic.resolve_mode("direct_profit", 40) == logic.MODES["direct_profit"]
    assert logic.resolve_mode("profit", 999)["w_expiry"] == 1.0  # clamped to 0-100


def test_weight_changes_the_ranking():
    # A: high profit, far from expiry.  B: low profit, expiring soon.
    a, b = _p("A", 100, 50, 400), _p("B", 60, 50, 60)
    entries = [(ING, [a, b])]
    top = lambda pct: logic.recommend_multi(entries, None, "profit", None, expiry_pct=pct)["items"][0]["product"]["id"]
    assert top(0) == "A"      # profit only
    assert top(100) == "B"    # expiry only
    assert top(None) == "A"   # default 80/20 keeps the previous behaviour


def test_response_reports_the_weights_used():
    r = logic.recommend_multi([(ING, [_p("A", 100, 50, 400)])], None, "lowcost", None, expiry_pct=30)
    assert r["mode"]["w_expiry"] == 0.3 and r["mode"]["w_price"] == 0.7 and r["mode"]["custom"]


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def test_api_accepts_and_validates_w_expiry(client):
    ok = client.get("/api/recommend/search", params={"q": "ibuprofen", "mode": "profit", "w_expiry": 40})
    assert ok.status_code == 200 and ok.json()["mode"]["w_expiry"] == 0.4 and ok.json()["mode"]["w_margin"] == 0.6
    assert client.get("/api/recommend/search", params={"q": "ibuprofen", "mode": "profit", "w_expiry": 101}).status_code == 422
    assert client.get("/api/recommend/search", params={"q": "ibuprofen", "mode": "profit", "w_expiry": 0}).json()["mode"]["w_margin"] == 1.0
