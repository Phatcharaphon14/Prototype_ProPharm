import re

SOLID_UNITS = {"เม็ด", "แคปซูล", "ซอง", "ชิ้น"}
PACK_UNITS = {"แผง", "ขวด", "กล่อง", "หลอด"}

_ML = re.compile(r"(?<![/\d.])(\d+(?:\.\d+)?)\s*ML", re.I) 
_TAB = re.compile(r"(?:(\d+)\s*[Xx]\s*)?(\d+)\s*'?\s*[Ss]\b")


def parse_pack(name: str | None, unit: str | None, strength: str | None, price: float) -> dict:
    text = name or ""
    ml = _ML.search(text)
    tab = _TAB.search(text)
    liquid_hint = bool(ml) or "ML" in (strength or "").upper()

    qty, label, group = None, None, "other"
    if unit in SOLID_UNITS:
        qty, label, group = 1, unit, "solid"
    elif ml and unit in PACK_UNITS:
        qty, label, group = float(ml.group(1)), "mL", "liquid"
    elif tab and unit in PACK_UNITS:
        qty = int(tab.group(2)) * (int(tab.group(1)) if tab.group(1) else 1)
        label, group = "เม็ด", "solid"
    elif liquid_hint:
        group = "liquid"
    unit_price = round(price / qty, 2) if qty else None
    return {
        "form_group": group, "pack_qty": qty, "pack_label": label,
        "unit_price": unit_price, "price_unit": f"฿/{label}" if label else None,
    }
