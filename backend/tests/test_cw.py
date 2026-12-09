"""ทดสอบ CW client/sync ด้วย CW จำลอง (ไม่ต่อเน็ต ไม่ใช้ DB)"""
import json
from datetime import date

import httpx
import pytest

from app import cw_sync
from app.cw_client import CwClient, CwError


def ok(data):
    return {"Result": "True", "Message": "Exe Success.", "ApiAuth": {"Token": "t"}, "Data": data}


def pager(n):
    return ok({"ListItems": {"ListItem": [{"Value": str(i)} for i in range(n)] if n > 1 else {"Value": "0"}}})


def client(handler):
    return CwClient(base_url="http://cw", license_code="L", secure_code="S", username="u", password="p",
                    transport=httpx.MockTransport(handler))


def test_expired_token_relogins_once_and_retries():
    state = {"expire": True, "logins": 0}

    def handler(req: httpx.Request):
        if req.url.path.endswith("/auth/login"):
            state["logins"] += 1
            return httpx.Response(200, json={"Result": "True", "Message": "Login Success.", "ApiAuth": {"Token": ""}})
        if state["expire"]:
            state["expire"] = False
            return httpx.Response(200, json={"Result": "False", "Message": "Token Account Expired"})
        return httpx.Response(200, json=pager(2))

    c = client(handler)
    assert c.product_pages(1000, "Id > 0") == [0, 1]
    assert state["logins"] == 2  # login แรก + login ใหม่หลัง token หมดอายุ


def test_expired_message_matches_even_with_http_200_and_extra_text():
    n = {"calls": 0}

    def handler(req):
        if req.url.path.endswith("/auth/login"):
            return httpx.Response(200, json={"Result": "True", "Message": "ok", "ApiAuth": {}})
        n["calls"] += 1
        return httpx.Response(200, json={"Result": "False", "Message": "Error: token account expired."})

    c = client(handler)
    with pytest.raises(CwError):  # ลองใหม่ครั้งเดียวเท่านั้น ไม่วนไม่รู้จบ
        c.product_pages(10, "Id > 0")
    assert n["calls"] == 2 and c.login_count == 2


def test_other_failure_raises_without_relogin():
    def handler(req):
        if req.url.path.endswith("/auth/login"):
            return httpx.Response(200, json={"Result": "True", "Message": "ok", "ApiAuth": {}})
        return httpx.Response(200, json={"Result": "False", "Message": "Sql Where Invalid"})

    c = client(handler)
    with pytest.raises(CwError, match="Sql Where"):
        c.product_pages(10, "x")
    assert c.login_count == 1


def test_login_failure_and_missing_config(monkeypatch):
    for k in ("CW", "PMC"):
        for n in ("LICENSE_CODE", "SECURE_CODE", "USERNAME", "USER_NAME", "PASSWORD"):
            monkeypatch.delenv(f"{k}_{n}", raising=False)
    def handler(req):
        return httpx.Response(200, json={"Result": "False", "Message": "Login Fail"})

    with pytest.raises(CwError, match="Login Fail"):
        client(handler).product_pages(10, "Id > 0")
    with pytest.raises(CwError, match="ยังไม่ได้ตั้งค่า"):
        CwClient(base_url="http://cw", license_code="", secure_code="", username="", password="").login()


def test_fetch_all_follows_four_steps_and_pages():
    calls = []

    def handler(req: httpx.Request):
        path = req.url.path.removeprefix("/propharm/pmc-data/")
        body = json.loads(req.content or b"{}")
        if path == "auth/login":
            return httpx.Response(200, json={"Result": "True", "Message": "ok", "ApiAuth": {}})
        calls.append((path, body.get("fPageIndex"), body.get("fSqlWhere")))
        if path == "product/pager":
            return httpx.Response(200, json=pager(2))
        if path == "product/data":
            rows = [{"Id": "1", "Product_Code": "P-1"}, {"Id": "2", "Product_Code": "P-2"}] if body["fPageIndex"] == 0 \
                else [{"Id": "3", "Product_Code": "P-3"}]
            return httpx.Response(200, json=ok({"Data_Products": {"Data_Product": rows}}))
        if path == "product-unit/pager":
            return httpx.Response(200, json=pager(2 if body["fSqlWhere"].endswith("= 1") else 1))
        if path == "product-unit/data":
            return httpx.Response(200, json=ok({"Data_ProductUnits": {"Data_ProductUnit": {"Id": f"u{body['fPageIndex']}"}}}))
        if path == "product-lot/pager":
            return httpx.Response(200, json=pager(1))
        if path == "product-lot/data":
            return httpx.Response(200, json=ok({"Data_ProductLots": {"Data_ProductLot": [
                {"Id": "l1", "Product_Id": "1"}, {"Id": "l9", "Product_Id": "3"}]}}))
        raise AssertionError(path)

    out = cw_sync.fetch_all(client(handler), workers=1, wanted=lambda p: p["Product_Code"] in ("P-1", "P-2"))
    assert [p["Id"] for p in out["products"]] == ["1", "2", "3"]
    assert [u["Id"] for u in out["units"]["1"]] == ["u0", "u1"]  # สินค้า 1 มี 2 หน้าของหน่วย
    assert [u["Id"] for u in out["units"]["2"]] == ["u0"]
    assert "3" not in out["units"]  # ไม่ผ่าน wanted จึงไม่ถูกยิงหน่วย
    assert [l["Id"] for l in out["lots"]["1"]] == ["l1"] and out["lots"]["2"] == []
    assert not any(c[0].startswith("product-unit") and c[2].endswith("= 3") for c in calls)


def unit(id, base_qty="1", price="10", default="False", shape="dict"):
    cls = {"Class": "1", "Percent": "0", "Price": price}
    prices = "" if price is None else {"ClassPrice": cls if shape == "dict" else [cls, {"Class": "2", "Price": "0"}]}
    return {"Id": id, "BaseUnit_Qty": base_qty, "IsDefault_Rt": default, "Unit_Name": "เม็ด", "Prices_Rt": prices}


def prod(**kw):
    return {"Id": "7", "Product_Code": "P-7", "Product_Name": "PARA 500MG. 10'S", "Cost_Avg": "5", "Qty_Bal": "20",
            "BaseProductUnit_Name": "เม็ด", "IsActive": "True", **kw}


def lot(exp, qty="3"):
    return {"Id": exp, "Product_Id": "7", "Qty_Bal": qty, "Exp_Date": f"{exp} 00:00:00"}


def test_build_product_usable_picks_earliest_live_lot_and_class1_price():
    row, reason = cw_sync.build_product(
        prod(), "paracetamol", [unit("a", price="12", shape="list"), unit("b", base_qty="10", price="90")],
        [lot("01/03/2030"), lot("01/01/2029"), lot("01/01/2027", qty="0")], date(2026, 12, 8))
    assert reason is None
    assert row["price"] == 12.0 and row["expiry_date"] == date(2029, 1, 1)  # lot ที่ qty=0 ไม่นับ
    assert row["strength"] == "500MG" and row["stock"] == 20 and row["unit"] == "เม็ด"


@pytest.mark.parametrize("ing,p,units,lots,why", [
    (None, prod(), [unit("a")], [lot("01/01/2029")], "ยังจับคู่ตัวยาไม่ได้"),
    ("x", prod(IsActive="False"), [unit("a")], [lot("01/01/2029")], "สินค้าถูกปิดใช้งาน"),
    ("x", prod(Qty_Bal="0"), [unit("a")], [lot("01/01/2029")], "ไม่มีของในคลัง"),
    ("x", prod(Cost_Avg="0"), [unit("a")], [lot("01/01/2029")], "ไม่มีต้นทุน"),
    ("x", prod(), [unit("a", price=None)], [lot("01/01/2029")], "ไม่มีราคาปลีก 1 ของหน่วยฐาน"),
    ("x", prod(), [unit("a", base_qty="10")], [lot("01/01/2029")], "ไม่มีราคาปลีก 1 ของหน่วยฐาน"),
    ("x", prod(Cost_Avg="50"), [unit("a", price="10")], [lot("01/01/2029")], "ราคาขายต่ำกว่าทุน"),
    ("x", prod(), [unit("a")], [], "ไม่มี lot ที่มีของพร้อมวันหมดอายุ"),
])
def test_build_product_skip_reasons(ing, p, units, lots, why):
    assert cw_sync.build_product(p, ing, units, lots, date(2026, 12, 8))[1] == why


def test_parse_cw_date_is_day_first():
    assert cw_sync.parse_cw_date("07/08/2029 00:00:00") == date(2029, 8, 7)
    assert cw_sync.parse_cw_date("") is None and cw_sync.parse_cw_date("bad") is None


def test_gateway_wrapped_json_and_gateway_error():
    def handler(req):
        if req.url.path.endswith("/auth/login"):
            return httpx.Response(200, json={"json": {"Result": "True", "Message": "Login Success.", "ApiAuth": {"Token": ""}}, "xml": "<x/>"})
        if req.url.path.endswith("/product/pager"):
            return httpx.Response(200, json={"json": pager(2), "xml": "<x/>"})
        return httpx.Response(502, json={"message": "Unable to get ProPharm API version"})

    c = client(handler)
    assert c.product_pages(1000, "Id > 0") == [0, 1]
    with pytest.raises(CwError, match="Unable to get"):
        c.unit_pages("1")


def test_fetch_live_lots_sums_in_stock_lots_and_picks_earliest_expiry():
    from datetime import date
    from app import cw_sync

    class Fake:
        def lot_pages(self, size, where):
            return [0]

        def lot_data(self, size, page, where):
            return [
                {"Product_Id": "5", "Qty_Bal": "10", "Exp_Date": "01/02/2030 00:00:00"},
                {"Product_Id": "5", "Qty_Bal": "4", "Exp_Date": "01/01/2029 00:00:00"},
                {"Product_Id": "5", "Qty_Bal": "0", "Exp_Date": "01/01/2027 00:00:00"},  # หมดแล้ว ไม่นับ
            ]
    assert cw_sync.fetch_live_lots(Fake(), ["5"]) == {"5": (14, date(2029, 1, 1))}
