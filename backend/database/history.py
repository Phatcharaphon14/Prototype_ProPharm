import random
from datetime import date, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import recommendation as logic
from app import repository as repo
from app.models import DispenseHistory, Product


def rebuild_history(session: Session, seed: int = 7) -> int:
    today = date.today()
    ingredients = {i["id"]: i for i in repo.list_ingredients(session)}
    rules = repo.get_rules(session)
    by_ing: dict[str, list[str]] = {}
    info: dict[str, tuple] = {}
    for pid, iid, brand, strength in session.execute(select(Product.id, Product.ingredient_id, Product.brand, Product.strength)):
        by_ing.setdefault(iid, []).append(pid)
        info[pid] = (iid, brand, strength)

    session.execute(delete(DispenseHistory))
    rnd = random.Random(seed)
    n = 0
    for m in repo.list_members(session, with_history=False):
        safe_products = [
            pid for iid, pids in by_ing.items() if not logic.watch_flags(ingredients[iid], m, rules) for pid in pids
        ]
        if not safe_products:
            continue
        for _ in range(rnd.choice([0, 1, 2, 2, 3, 3, 4, 5])):
            pid = rnd.choice(safe_products)
            session.add(DispenseHistory(
                member_id=m["id"], product_id=pid, dispensed_on=today - timedelta(days=rnd.randint(5, 500)),
                ingredient_id=info[pid][0], brand=info[pid][1], strength=info[pid][2],
            ))
            n += 1
    session.flush()
    return n
