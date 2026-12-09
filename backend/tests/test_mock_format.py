"""ทดสอบว่าไฟล์สินค้าจำลองมีคอลัมน์และรูปแบบการพิมพ์เหมือนไฟล์จริง (ProPharm_product.csv) และไฟล์ขายเหมือน Sheet12
ชุดแรกไม่ใช้ DB; การเทียบสถิติกับไฟล์จริงข้ามถ้าไม่มีไฟล์จริงในเครื่อง; ชุดสุดท้ายตรวจข้อมูลที่นำเข้าใน DB"""
import csv
import os
import re
import tempfile
from collections import Counter
from pathlib import Path

import pytest

from database.mock import mock_products as mp
from database.import_csv import base_price, clean_name

REAL = Path(r"C:/Users/Phatcharapon/Downloads/ProPharm_product.csv")
EXPECTED_HEADER = ["ลำดับ", "รหัสสินค้า", "ชื่อสินค้า(เต็ม)", "จำนวนคงเหลือ", "หน่วยฐาน", "บริษัทจำหน่าย",
                   "ราคาทุนรับหลังสุด", "ราคาปลีก 1", "ราคาปลีก 4", "บริษัทผลิต", "จำนวนต่ำ", "จำนวนสูง"]
SALES_HEADER = ["Product name", "Unit", "Quantity", "Cost", "Sales", "Profit", "GPM"]


@pytest.fixture(scope="module")
def files():
    with tempfile.TemporaryDirectory() as d:  # ไม่ใช้ tmp_path (โฟลเดอร์ pytest-of-user ในเครื่องนี้เข้าไม่ได้)
        mp.write_all(d, seed=123, sales_lines=600)
        yield Path(d)


@pytest.fixture(scope="module")
def prod_rows(files):
    with open(files / mp.PRODUCT_FILE, encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


TIER = re.compile(r"^[^\[\]:\n]+(\[\d+\])?: \d+\.0000$")


# ---------- ไฟล์สินค้า ----------
def test_header_is_identical_to_real_file(prod_rows):
    assert prod_rows[0] == EXPECTED_HEADER
    if REAL.exists():
        with open(REAL, encoding="utf-8-sig", newline="") as f:
            assert next(csv.reader(f)) == prod_rows[0]


def test_file_level_format_matches_real(files):
    raw = (files / mp.PRODUCT_FILE).read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")  # ไม่มี BOM
    n_rows = raw.count(b"\r\n")
    # ตัวคั่นแถวเป็น CRLF; บรรทัดใหม่ในเซลล์ราคาเป็น LF เดี่ยว
    assert n_rows == len(list(csv.reader(raw.decode("utf-8").splitlines(keepends=False))) ) or n_rows > 2000
    inner_lf = raw.count(b"\n") - n_rows
    assert inner_lf > 0 and b"\r\r" not in raw
    if REAL.exists():
        real = REAL.read_bytes()
        assert real.count(b"\r\n") > 0 and not real.startswith(b"\xef\xbb\xbf")


def test_every_cell_follows_real_format(prod_rows):
    body = prod_rows[1:]
    assert len(body) > 1500
    assert all(len(r) == 12 for r in body)
    assert [int(r[0]) for r in body] == list(range(1, len(body) + 1))  # ลำดับ 1..N
    codes = [r[1] for r in body]
    assert all(re.fullmatch(r"P-\d+", c) for c in codes) and len(set(codes)) == len(codes)
    assert min(int(c[2:]) for c in codes) >= mp.FIRST_CODE  # ไม่ชนรหัสของไฟล์จริง (สูงสุด P-11429)
    assert [r[2] for r in body] == sorted(r[2] for r in body)  # เรียงตามชื่อเหมือนไฟล์จริง
    for r in body:
        seq, code, name, stock, unit, sup, cost, r1, r4, mk, low, high = r
        assert name and re.fullmatch(r"\d+", stock) and unit
        for company in (sup, mk):
            assert company == "" or re.fullmatch(r"SPR-2[45]-\d{1,3}: .+", company)
        assert re.fullmatch(r"(0|[1-9]\d*(\.\d{1,3}[1-9]?)?|0\.\d{0,3}[1-9])", cost) or re.fullmatch(r"\d+\.\d{1,4}", cost)
        assert not cost.endswith("0") or cost == "0" or "." not in cost, f"ทุนห้ามมีศูนย์ท้าย: {cost}"
        for cell in (r1, r4):
            for line in cell.split("\n"):
                assert TIER.match(line) or line.endswith(":"), f"รูปแบบราคาผิด: {line!r}"
        first = r1.split("\n")[0]
        assert re.match(r"^[^\[\]:]+(\[1\])?: ", first)  # ชั้นแรกเป็นหน่วยฐาน [1] หรือไม่มีวงเล็บ
        assert first.split("[")[0].split(":")[0] == unit  # ชั้นแรกตรงกับหน่วยฐาน
        assert re.fullmatch(r"\d+", low) and re.fullmatch(r"\d+", high)
        assert (low == "0") == (high == "0") and int(high) >= int(low)
        for line in r1.split("\n"):
            price = float(line.rsplit(": ", 1)[1])
            assert price == int(price)  # ราคาเป็นจำนวนเต็มบาท เหมือนไฟล์จริง


def test_quoting_is_minimal_like_real(files):
    text = (files / mp.PRODUCT_FILE).read_text(encoding="utf-8")
    lines = text.split("\r\n")
    # เซลล์ที่ไม่มีคอมมา/บรรทัดใหม่ต้องไม่ถูกใส่เครื่องหมายคำพูด
    assert '"P-' not in text and '"1"' not in text
    assert any(',"SPR-24-' in ln for ln in lines) or ',"SPR-' in text  # ชื่อบริษัทที่มีคอมมาถูกครอบ "..."


def test_name_conventions(prod_rows):
    names = [r[2] for r in prod_rows[1:]]
    markers = Counter(re.match(r"^(\*P\*\*|\*สบ\.|\*\*W\*\*|\*W\*\*|S\*|W\*\*|P\*\*|สบ\*|สบ\.|\*\*|\*)?", n)[1] for n in names)
    assert markers[None] / len(names) > 0.7 and sum(v for k, v in markers.items() if k) > 0  # มีคำนำหน้าเหมือนไฟล์จริง
    assert any(re.search(r"\d+MG\.\d+'S", n) for n in names)          # BRAND 500MG.10'S
    assert any(re.search(r"SYRUP \d+ML\.|\)\s\d+ML\.$", n) for n in names)  # ยาน้ำ
    assert any("(" in n and re.search(r"\(ส|\(รส", n) for n in names)  # คำอธิบายสี/รสในวงเล็บ
    # ชื่อต้องผ่านตัวล้างคำนำหน้าของระบบนำเข้าได้ (ไม่เหลือเครื่องหมาย * หรือ S*/P** นำหน้า)
    assert all(not re.match(r"^[*PSWpsw]?\*", clean_name(n)) for n in names)


def test_base_price_parses_for_all_drug_rows(prod_rows, files):
    with open(files / mp.MAP_FILE, encoding="utf-8-sig", newline="") as f:
        mapped = {r["รหัสสินค้า"] for r in csv.DictReader(f)}
    by_code = {r[1]: r for r in prod_rows[1:]}
    assert len(mapped) > 1500
    for code in mapped:
        assert base_price(by_code[code][7]) > 0 and float(by_code[code][6]) > 0


def test_distribution_is_close_to_real_file(prod_rows):
    if not REAL.exists():
        pytest.skip("ไม่มีไฟล์จริงในเครื่อง")
    with open(REAL, encoding="utf-8-sig", newline="") as f:
        real = list(csv.reader(f))[1:]
    mock = prod_rows[1:]
    share = lambda rows, pred: sum(1 for r in rows if pred(r)) / len(rows)
    # สัดส่วนของแถวที่เป็นยา (มีราคาทุน) ในไฟล์จริงและไฟล์จำลองเทียบกันตรง ๆ ไม่ได้ จึงเทียบเฉพาะแถวที่มีต้นทุน > 0
    real = [r for r in real if r[6] not in ("0", "") and re.search(r"MG|ML|MCG", r[2], re.I)]
    mock = [r for r in mock if r[6] not in ("0", "") and re.search(r"MG|ML|MCG", r[2], re.I)]
    for name, pred, tol in [
        ("ผู้จำหน่ายว่าง", lambda r: r[5] == "", 0.10),
        ("ผู้ผลิตว่าง", lambda r: r[9] == "", 0.10),
        ("ปลีก4 เท่าปลีก1", lambda r: r[7] == r[8], 0.12),
        ("ปลีก4 เป็นศูนย์", lambda r: r[8].split("\n")[0].endswith("0.0000") and r[8].split(": ")[1].startswith("0.0000"), 0.12),
        ("มีหลายชั้นราคา", lambda r: "\n" in r[7], 0.15),
        ("ชั้นแรกมี [1]", lambda r: "[1]" in r[7].split("\n")[0], 0.12),
        ("ตั้งจำนวนต่ำ/สูง", lambda r: r[10] != "0", 0.15),
        ("มีคำนำหน้าชื่อ", lambda r: r[2][0] in "*PSWสบ" and r[2][:2] != "PA", 0.10),
    ]:
        a, b = share(real, pred), share(mock, pred)
        assert abs(a - b) <= tol, f"{name}: จริง {a:.2f} vs จำลอง {b:.2f}"
    units_real = {r[4] for r in real}
    assert {r[4] for r in mock} <= units_real | {"หลอด", "กป."}  # หน่วยฐานของยาจำลองอยู่ในชุดที่พบในไฟล์จริง


# ---------- ไฟล์ขาย Sheet12 ----------
NUM = re.compile(r"^\(?\d{1,3}(,\d{3})*\.\d{2}\)?$")


def test_sales_file_matches_sheet12_format(files, prod_rows):
    raw = (files / mp.SALES_FILE).read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in raw  # LF แบบ Google Sheets export
    with open(files / mp.SALES_FILE, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == SALES_HEADER
    names = {r[2] for r in prod_rows[1:]}
    n_service = n_return = 0
    for name, unit, qty, cost, sales, profit, gpm in rows[1:]:
        assert all(NUM.match(v) for v in (qty, cost, sales, profit)) and re.fullmatch(r"-?\d+\.\d{2}%", gpm)
        if name == mp.SERVICE_NAME:
            n_service += 1
            assert (unit, qty, cost, gpm) == ("ครั้ง", "1.00", "0.00", "100.00%") and sales == profit
            continue
        assert name in names, f"ชื่อสินค้าในไฟล์ขายต้องมีในรายการสินค้า: {name}"
        neg = qty.startswith("(")
        assert all(v.startswith("(") == neg for v in (qty, cost, sales, profit))  # ยกเลิก/คืน: วงเล็บทั้ง 4 ช่อง GPM เป็นบวก
        n_return += neg
        f = lambda v: float(v.strip("()").replace(",", ""))
        assert abs((f(sales) - f(cost)) - f(profit)) <= 0.011
        # GPM คิดจากกำไรที่ยังไม่ปัดเศษ (ปัดเป็นสตางค์ทีหลัง) จึงต่างจาก Profit/Sales ที่เห็นได้เล็กน้อย เหมือนไฟล์จริง
        assert abs(f(profit) / f(sales) * 100 - float(gpm[:-1])) <= 0.5 / f(sales) + 0.011
    assert n_service > 30 and n_return >= 1


# ---------- ข้อมูลที่นำเข้าใน DB ----------
needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="ไม่มี DATABASE_URL")


@needs_db
def test_imported_mock_products_are_flagged_and_do_not_touch_real():
    from sqlalchemy import func, select
    from app import connection
    from app.models import Product
    with connection.SessionLocal() as s:
        mock_n = s.scalar(select(func.count()).select_from(Product).where(Product.is_mock))
        real_n = s.scalar(select(func.count()).select_from(Product).where(~Product.is_mock))
        bad = s.scalar(select(func.count()).select_from(Product).where(Product.is_mock, ~Product.id.like("P-2%")))
        old = s.scalar(select(func.count()).select_from(Product).where(Product.id.like("MOCK-%")))
    assert mock_n > 1500 and real_n >= 1 and bad == 0 and old == 0
