
import os
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from .models import RLS_TABLES, Base

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _url(raw: str) -> URL:
    _, _, rest = raw.partition("://")
    cred, _, hostpart = rest.rpartition("@")
    user, _, password = cred.partition(":")
    hostport, _, dbname = hostpart.partition("/")
    host, _, port = hostport.partition(":")
    return URL.create(
        "postgresql+psycopg",
        username=unquote(user),
        password=unquote(password),
        host=host,
        port=int(port or 5432),
        database=dbname.split("?")[0] or "postgres",
    )


def _make_engine():
    raw = os.environ.get("DATABASE_URL")
    if not raw:
        raise RuntimeError("ไม่พบ DATABASE")

    if os.environ.get("VERCEL"):
        # serverless: no in-process pool (Supabase's pooler does the pooling); no prepared statements for pgbouncer
        return create_engine(_url(raw), poolclass=NullPool, connect_args={"prepare_threshold": None})
    return create_engine(_url(raw), pool_size=5, max_overflow=2, pool_pre_ping=True, pool_recycle=1800)


_engine = None
_Session: sessionmaker[Session] | None = None


def get_engine():
    global _engine, _Session
    if _engine is None:
        _engine = _make_engine()
        _Session = sessionmaker(_engine, expire_on_commit=False)
    return _engine


def SessionLocal() -> Session:
    get_engine()
    return _Session()


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


_LIGHT_MIGRATIONS = [
    "ALTER TABLE members ADD COLUMN IF NOT EXISTS sex text",
    "ALTER TABLE members ADD COLUMN IF NOT EXISTS weight_kg numeric(5,1)",
    "ALTER TABLE members ADD COLUMN IF NOT EXISTS height_cm numeric(5,1)",
    "ALTER TABLE products ADD COLUMN IF NOT EXISTS is_mock boolean NOT NULL DEFAULT false",
    "ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS class_id text REFERENCES drug_classes(id)",
    "ALTER TABLE members ADD COLUMN IF NOT EXISTS phone text",
    "ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS usage text",
    "ALTER TABLE dispense_history ADD COLUMN IF NOT EXISTS quantity integer NOT NULL DEFAULT 1",
    "ALTER TABLE IF EXISTS cw_products ADD COLUMN IF NOT EXISTS map_confidence text",
    "ALTER TABLE dispense_history ADD COLUMN IF NOT EXISTS ingredient_id text REFERENCES ingredients(id)",
    "ALTER TABLE dispense_history ADD COLUMN IF NOT EXISTS brand text",
    "ALTER TABLE dispense_history ADD COLUMN IF NOT EXISTS strength text",
    "UPDATE dispense_history h SET ingredient_id = p.ingredient_id, brand = p.brand, strength = p.strength "
    "FROM products p WHERE p.id = h.product_id AND h.ingredient_id IS NULL",
    "ALTER TABLE dispense_history DROP CONSTRAINT IF EXISTS dispense_history_product_id_fkey",
    "UPDATE products SET is_mock = true WHERE id LIKE 'MOCK-%' AND NOT is_mock",
]


CATALOG_VIEW_SQL = """
CREATE OR REPLACE VIEW drug_catalog WITH (security_invoker = true) AS
SELECT p.id AS product_id,
       p.brand,
       i.name_en AS generic_name,
       p.stock,
       g.name_th AS class_group,
       c.name_th AS class_type,
       (SELECT string_agg(sy.name_th, ', ' ORDER BY sy.sort)
          FROM symptom_ingredients si JOIN symptoms sy ON sy.id = si.symptom_id
         WHERE si.ingredient_id = i.id) AS symptoms,
       p.cost,
       p.price,
       p.unit,
       p.expiry_date
  FROM products p
  JOIN ingredients i ON i.id = p.ingredient_id
  LEFT JOIN drug_classes c ON c.id = i.class_id
  LEFT JOIN drug_classes g ON g.id = c.parent_id
"""


def create_schema(drop_first: bool = False) -> None:
    engine = get_engine()
    if drop_first:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        for stmt in _LIGHT_MIGRATIONS:
            conn.execute(text(stmt))
        conn.execute(text(CATALOG_VIEW_SQL))
        for t in RLS_TABLES:
            conn.execute(text(f'ALTER TABLE "{t}" ENABLE ROW LEVEL SECURITY'))
