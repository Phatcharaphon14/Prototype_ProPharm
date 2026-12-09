"""จับคู่สินค้า CW กับตัวยาจาก "ชื่อสามัญ" (Product_NameGeneric) ของ CW สำหรับสินค้าที่ยังไม่อยู่ในตารางจับคู่ CSV
ใช้เมื่อชื่อสามัญตรงทั้งชุดเท่านั้น (ยาผสมที่มีตัวยาอื่นปนจะไม่ถูกจับ) และข้ามยาฉีด ร่างโดย AI รอเภสัชกรตรวจ (ความมั่นใจ "กลาง")"""
import re

# ตัวยา -> ชุดชื่อสามัญที่ยอมรับ (แต่ละชุดคือเซตของชื่อที่ตัดเครื่องหมาย/เกลือ HBr HCl ออกแล้ว)
RULES: dict[str, list[frozenset[str]]] = {
    "diosmectite": [frozenset({"dioctahedralsmectite"}), frozenset({"diosmectite"})],
    "hyoscine": [frozenset({"hyoscinenbutylbromide"}), frozenset({"hyoscinebutylbromide"})],
    "lysozyme": [frozenset({"lysozymechloride"}), frozenset({"lysozyme"})],
    "acetylcysteine": [frozenset({"acetylcysteine"})],
    "bromhexine_dextromethorphan": [frozenset({"dextromethorphan", "bromhexine"})],
}
NAME_MAP_IDS = set(RULES)
_SALT = re.compile(r"\b(hbr|hcl|hydrobromide|hydrochloride)\b")
_INJECTION = re.compile(r"\b(inj|injection|amp|ampoule)\b", re.I)


def _tokens(generic: str) -> frozenset[str]:
    parts = re.split(r"[,+/;]", _SALT.sub("", generic.lower()))
    return frozenset(t for t in (re.sub(r"[^a-z0-9]", "", x) for x in parts) if t)


def ingredient_for(generic: str | None, name: str | None) -> str | None:
    if not generic or _INJECTION.search(name or ""):
        return None
    toks = _tokens(generic)
    for ingredient_id, accepted in RULES.items():
        if toks in accepted:
            return ingredient_id
    return None
