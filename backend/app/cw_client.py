"""ไคลเอนต์เรียก API ของ CW (pmc-data)

- login ครั้งเดียวแล้วใช้ session ซ้ำ (~15 นาที) ถ้า CW ตอบ Result="False" และ Message มี "Token Account Expired"
  จะ login ใหม่แล้วยิงซ้ำ 1 ครั้ง (ดัก Message ตามที่ CW กำหนด ไม่ใช้ HTTP status)
- ค่า URL/รหัสผ่านอ่านจากตัวแปรสภาพแวดล้อม (backend/.env) ไม่เขียนลงโค้ด
"""
import logging
import os
import threading
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
from dotenv import load_dotenv

log = logging.getLogger("app.cw")
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
TOKEN_EXPIRED = "token account expired"
BASE = "/propharm/pmc-data"


def _env(*names: str) -> str:
    """อ่านตัวแปรสภาพแวดล้อมตัวแรกที่มีค่า (รองรับทั้งชื่อ CW_* และ PMC_* ตามที่ใช้ใน Postman/.env)"""
    for n in names:
        if os.environ.get(n):
            return os.environ[n]
    return ""


def flag(name: str, default: bool = False) -> bool:
    v = os.environ.get(name)
    return default if v is None else v.strip().lower() in ("1", "true", "yes", "on")


def cw_configured() -> bool:
    return all([_env("CW_LICENSE_CODE", "PMC_LICENSE_CODE"), _env("CW_SECURE_CODE", "PMC_SECURE_CODE"),
                _env("CW_USERNAME", "PMC_USER_NAME", "PMC_USERNAME"), _env("CW_PASSWORD", "PMC_PASSWORD")])


class CwError(RuntimeError):
    pass


def as_list(v) -> list:
    """CW คืน list เมื่อมีหลายรายการ, dict เมื่อมีรายการเดียว และสตริงว่างเมื่อไม่มีข้อมูล"""
    if v in (None, ""):
        return []
    return v if isinstance(v, list) else [v]


class CwClient:
    def __init__(self, base_url=None, license_code=None, secure_code=None, username=None, password=None,
                 transport: httpx.BaseTransport | None = None, timeout: float = 60.0):
        self.base_url = (base_url or _env("CW_BASE_URL", "PMC_BASE_URL", "PMC_URL") or "https://poc-propharm-be.vercel.app").rstrip("/")
        self.license_code = license_code or _env("CW_LICENSE_CODE", "PMC_LICENSE_CODE")
        self.secure_code = secure_code or _env("CW_SECURE_CODE", "PMC_SECURE_CODE")
        self.username = username or _env("CW_USERNAME", "PMC_USER_NAME", "PMC_USERNAME")
        self.password = password or _env("CW_PASSWORD", "PMC_PASSWORD")
        self._http = httpx.Client(base_url=self.base_url, transport=transport, timeout=timeout)
        self._lock = threading.Lock()
        self._login_gen = 0  # นับครั้งที่ login เพื่อไม่ให้หลายเธรด login ซ้อนกัน
        self._token = ""
        self.login_count = 0

    @property
    def configured(self) -> bool:
        return all([self.license_code, self.secure_code, self.username, self.password])

    def close(self):
        self._http.close()

    # ---------- auth ----------
    def _auth_headers(self) -> dict:
        return {"Token": self._token} if self._token else {}

    def login(self, seen_gen: int | None = None) -> None:
        with self._lock:
            if seen_gen is not None and seen_gen != self._login_gen:
                return  # เธรดอื่น login ใหม่ไปแล้ว
            if not self.configured:
                raise CwError("ยังไม่ได้ตั้งค่า CW_LICENSE_CODE / CW_SECURE_CODE / CW_USERNAME / CW_PASSWORD ใน .env")
            body = {
                "fReqDateTime": datetime.now(ZoneInfo("Asia/Bangkok")).strftime("%Y/%m/%d %H:%M:%S"),
                "fLicenseCode": self.license_code, "fSecureCode": self.secure_code,
                "fUsername": self.username, "fPassword": self.password,
            }
            data = self._post_raw(f"{BASE}/auth/login", body, auth=False)
            if str(data.get("Result")) != "True":
                log.error("CW login failed: %s", data.get("Message"))
                raise CwError(f"login ไม่สำเร็จ: {data.get('Message')}")
            self._token = (data.get("ApiAuth") or {}).get("Token") or ""
            self._login_gen += 1
            self.login_count += 1
            log.info("CW login ok (#%d) base=%s", self.login_count, self.base_url)

    def _post_raw(self, path: str, body: dict, auth: bool = True) -> dict:
        r = self._http.post(path, json=body, headers=self._auth_headers() if auth else None)
        try:
            data = r.json()
        except ValueError:
            raise CwError(f"CW ตอบกลับไม่ใช่ JSON (HTTP {r.status_code})") from None
        if not isinstance(data, dict):
            raise CwError(f"CW ตอบกลับรูปแบบไม่ถูกต้อง (HTTP {r.status_code})")
        if isinstance(data.get("json"), dict):  # gateway ห่อผลลัพธ์เป็น {"json": {...}, "xml": "..."}
            data = data["json"]
        if "Result" not in data:  # เช่น {"message": "Unable to ..."} จาก gateway
            raise CwError(str(data.get("message") or f"CW ตอบกลับไม่มี Result (HTTP {r.status_code})"))
        return data

    def call(self, path: str, body: dict) -> dict:
        """ยิง API; ถ้า token หมดอายุ (ดูจาก Message) จะ login ใหม่แล้วลองอีกครั้ง"""
        if self._login_gen == 0:
            self.login(seen_gen=0)
        for attempt in (1, 2):
            gen = self._login_gen
            data = self._post_raw(f"{BASE}/{path}", body)
            if str(data.get("Result")) == "True":
                log.debug("CW call ok %s", path)
                return data
            msg = str(data.get("Message") or "")
            if attempt == 1 and TOKEN_EXPIRED in msg.lower():
                log.info("CW token expired, logging in again")
                self.login(seen_gen=gen)
                continue
            raise CwError(msg or "CW ตอบ Result=False")
        raise CwError("ไม่สามารถต่อ session ใหม่ได้")  # pragma: no cover

    # ---------- 4 ขั้นตอนของสินค้า ----------
    def product_pages(self, page_size: int, where: str) -> list[int]:
        """get-pager-product → ค่า Value ของแต่ละหน้า"""
        d = self.call("product/pager", {"fPageSize": page_size, "fSqlWhere": where})
        return _pager_values(d)

    def product_data(self, page_size: int, page_index: int, where: str) -> list[dict]:
        """get-data-product → รายการสินค้า (มี Id)"""
        d = self.call("product/data", {"fPageSize": page_size, "fPageIndex": page_index, "fSqlWhere": where})
        return as_list(((d.get("Data") or {}).get("Data_Products") or {}).get("Data_Product"))

    def unit_pages(self, product_id: str, page_size: int = 1000) -> list[int]:
        """get-pager-product-unit → จำนวนหน้าของหน่วยของสินค้า"""
        d = self.call("product-unit/pager", {
            "fPageSize": page_size, "fPageIndex": 0, "fSqlWhere": f"Product_Id = {int(product_id)}"})
        return _pager_values(d)

    def unit_data(self, product_id: str, page_index: int, page_size: int = 1000) -> list[dict]:
        """get-data-product-unit"""
        d = self.call("product-unit/data", {
            "fPageSize": page_size, "fPageIndex": page_index, "fSqlWhere": f"Product_Id = {int(product_id)}"})
        return as_list(((d.get("Data") or {}).get("Data_ProductUnits") or {}).get("Data_ProductUnit"))

    # ---------- lot (วันหมดอายุ) ----------
    def lot_pages(self, page_size: int, where: str) -> list[int]:
        d = self.call("product-lot/pager", {"fPageSize": page_size, "fSqlWhere": where})
        return _pager_values(d)

    def lot_data(self, page_size: int, page_index: int, where: str) -> list[dict]:
        d = self.call("product-lot/data", {"fPageSize": page_size, "fPageIndex": page_index, "fSqlWhere": where})
        return as_list(((d.get("Data") or {}).get("Data_ProductLots") or {}).get("Data_ProductLot"))


def _pager_values(d: dict) -> list[int]:
    items = as_list(((d.get("Data") or {}).get("ListItems") or {}).get("ListItem"))
    return [int(i["Value"]) for i in items]
