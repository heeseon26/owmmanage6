from __future__ import annotations

import json
import os
import re
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from sqlalchemy import (
    Boolean, Column, Date, DateTime, ForeignKey, Integer, MetaData, String, Table,
    Text, UniqueConstraint, create_engine, event, func, select,
)
from sqlalchemy.engine import Engine

metadata = MetaData()

vendors = Table(
    "vendors", metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String(200), nullable=False, unique=True),
    Column("chat_name", String(300)),
    Column("payment_memo", Text),
    Column("bank_name", String(100)),
    Column("account_number", String(120)),
    Column("account_holder", String(150)),
    Column("is_active", Boolean, nullable=False, default=True),
    Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
)

products = Table(
    "products", metadata,
    Column("id", Integer, primary_key=True),
    Column("vendor_id", Integer, ForeignKey("vendors.id"), nullable=False),
    Column("name", String(300), nullable=False),
    Column("default_unit_price", Integer),
    Column("is_active", Boolean, nullable=False, default=True),
    Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
    UniqueConstraint("vendor_id", "name", name="uq_product_vendor_name"),
)

orders = Table(
    "orders", metadata,
    Column("id", Integer, primary_key=True),
    Column("order_no", String(60), nullable=False, unique=True),
    Column("vendor_id", Integer, ForeignKey("vendors.id"), nullable=False),
    Column("order_date", Date, nullable=False),
    Column("chat_name", String(300)),
    Column("memo", Text),
    Column("source_label", String(160)),
    Column("created_by", String(100)),
    Column("is_cancelled", Boolean, nullable=False, default=False),
    Column("legacy_import", Boolean, nullable=False, default=False),
    Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
)

order_items = Table(
    "order_items", metadata,
    Column("id", Integer, primary_key=True),
    Column("order_id", Integer, ForeignKey("orders.id"), nullable=False),
    Column("product_id", Integer, ForeignKey("products.id")),
    Column("product_name", String(300), nullable=False),
    Column("unit_price", Integer, nullable=False, default=0),
    Column("ordered_qty", Integer, nullable=False),
    Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
)

receipts = Table(
    "receipts", metadata,
    Column("id", Integer, primary_key=True),
    Column("order_item_id", Integer, ForeignKey("order_items.id"), nullable=False),
    Column("received_date", Date, nullable=False),
    Column("received_qty", Integer, nullable=False),
    Column("checked_by", String(100)),
    Column("memo", Text),
    Column("delivery_photo_url", Text),
    Column("statement_url", Text),
    Column("payable_amount_override", Integer),
    Column("payment_required", Boolean, nullable=False, default=True),
    Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
)

payments = Table(
    "payments", metadata,
    Column("id", Integer, primary_key=True),
    Column("receipt_id", Integer, ForeignKey("receipts.id"), nullable=False),
    Column("payment_date", Date, nullable=False),
    Column("amount", Integer, nullable=False),
    Column("paid_by", String(100)),
    Column("bank_name", String(100)),
    Column("account_number", String(120)),
    Column("account_holder", String(150)),
    Column("memo", Text),
    Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
)


def normalize_database_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    url = url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://"):]
    if url.startswith("postgresql://") and "+psycopg2" not in url:
        return "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


def make_engine(database_url: Optional[str] = None, sqlite_path: Optional[str] = None) -> Engine:
    url = normalize_database_url(database_url or os.getenv("DATABASE_URL"))
    if not url:
        path = Path(sqlite_path or "data/optima_direct.db")
        path.parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{path.resolve()}"
    kwargs = {"future": True, "pool_pre_ping": True}
    if url.startswith("sqlite:"):
        kwargs["connect_args"] = {"check_same_thread": False}
    engine = create_engine(url, **kwargs)
    if url.startswith("sqlite:"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, connection_record):  # pragma: no cover
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()
    return engine


def _as_date(value: str | date | None, fallback: Optional[date] = None) -> date:
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            pass
    return fallback or date.today()


def _insert_vendor_product(conn, vendor_ids, product_ids, vendor_name, chat_name, product_name, unit_price=0):
    vendor_id = vendor_ids.get(vendor_name)
    if vendor_id is None:
        result = conn.execute(vendors.insert().values(
            name=vendor_name, chat_name=chat_name, is_active=True, created_at=datetime.now()
        ))
        vendor_id = int(result.inserted_primary_key[0])
        vendor_ids[vendor_name] = vendor_id
    key = (vendor_name, product_name)
    product_id = product_ids.get(key)
    if product_id is None:
        result = conn.execute(products.insert().values(
            vendor_id=vendor_id, name=product_name,
            default_unit_price=int(unit_price or 0) or None,
            is_active=True, created_at=datetime.now(),
        ))
        product_id = int(result.inserted_primary_key[0])
        product_ids[key] = product_id
    return vendor_id, product_id


def seed_database(engine: Engine, seed_path: str) -> None:
    """Idempotently sync bundled reference data without overwriting user-entered records."""
    payload = json.loads(Path(seed_path).read_text(encoding="utf-8"))
    with engine.begin() as conn:
        vendor_ids = {r._mapping["name"]: int(r._mapping["id"]) for r in conn.execute(select(vendors.c.id, vendors.c.name))}
        product_ids = {(r._mapping["vendor_name"], r._mapping["name"]): int(r._mapping["id"]) for r in conn.execute(
            select(products.c.id, products.c.name, vendors.c.name.label("vendor_name"))
            .select_from(products.join(vendors, products.c.vendor_id == vendors.c.id))
        )}

        for v in payload.get("vendors", []):
            vendor_id = vendor_ids.get(v["name"])
            if vendor_id is None:
                result = conn.execute(vendors.insert().values(
                    name=v["name"], chat_name=v.get("chat_name"), payment_memo=v.get("payment_memo"),
                    bank_name=v.get("bank_name"), account_number=v.get("account_number"),
                    account_holder=v.get("account_holder"), is_active=True, created_at=datetime.now(),
                ))
                vendor_id = int(result.inserted_primary_key[0])
                vendor_ids[v["name"]] = vendor_id
            else:
                current = conn.execute(select(vendors).where(vendors.c.id == vendor_id)).first()._mapping
                patch = {}
                for field in ("chat_name", "payment_memo", "bank_name", "account_number", "account_holder"):
                    if not current.get(field) and v.get(field):
                        patch[field] = v.get(field)
                if patch:
                    conn.execute(vendors.update().where(vendors.c.id == vendor_id).values(**patch))

            for prod in v.get("products", []):
                key = (v["name"], prod["name"])
                product_id = product_ids.get(key)
                if product_id is None:
                    result = conn.execute(products.insert().values(
                        vendor_id=vendor_id, name=prod["name"], default_unit_price=prod.get("default_unit_price"),
                        is_active=True, created_at=datetime.now(),
                    ))
                    product_ids[key] = int(result.inserted_primary_key[0])
                elif prod.get("default_unit_price"):
                    current_price = conn.execute(select(products.c.default_unit_price).where(products.c.id == product_id)).scalar_one()
                    if not current_price:
                        conn.execute(products.update().where(products.c.id == product_id).values(default_unit_price=int(prod["default_unit_price"])))

        def add_imported(rec: dict, order_no: str, source_label: str):
            if conn.execute(select(orders.c.id).where(orders.c.order_no == order_no)).scalar_one_or_none():
                return
            vendor_id, product_id = _insert_vendor_product(
                conn, vendor_ids, product_ids, rec["vendor"], rec.get("chat_name"),
                rec["product"], rec.get("unit_price") or 0,
            )
            result = conn.execute(orders.insert().values(
                order_no=order_no, vendor_id=vendor_id, order_date=_as_date(rec.get("order_date")),
                chat_name=rec.get("chat_name"), memo=rec.get("memo"), source_label=source_label,
                created_by="기존 엑셀", legacy_import=True, is_cancelled=False, created_at=datetime.now(),
            ))
            order_id = int(result.inserted_primary_key[0])
            result = conn.execute(order_items.insert().values(
                order_id=order_id, product_id=product_id, product_name=rec["product"],
                unit_price=int(rec.get("unit_price") or 0), ordered_qty=int(rec.get("ordered_qty") or 0),
                created_at=datetime.now(),
            ))
            item_id = int(result.inserted_primary_key[0])
            received_qty = int(rec.get("received_qty") or 0)
            if received_qty > 0:
                conn.execute(receipts.insert().values(
                    order_item_id=item_id,
                    received_date=_as_date(rec.get("received_date"), _as_date(rec.get("order_date"))),
                    received_qty=received_qty, checked_by="기존 엑셀", memo=rec.get("receipt_memo") or "기존 입고 기록",
                    delivery_photo_url=rec.get("delivery_photo_url"), statement_url=rec.get("statement_url"),
                    payable_amount_override=rec.get("payable_amount_override"),
                    payment_required=bool(rec.get("payment_required", rec.get("legacy_received_payment_required", False))),
                    created_at=datetime.now(),
                ))

        for legacy in payload.get("legacy_orders", []):
            add_imported(legacy, f"LEG-{int(legacy.get('source_row', 0)):04d}", "직거래주문관리")
        for rec in payload.get("imported_orders", []):
            add_imported(rec, str(rec.get("source_id") or f"IMP-{datetime.now().timestamp()}"), rec.get("source_label") or "가져온 기록")


def _repair_previous_reference_import(engine: Engine) -> None:
    """Hide obsolete v1/v2 July Lipoday placeholder rows only when they remain untouched legacy imports."""
    from sqlalchemy import text
    old_order_nos = [f"LEG-{i:04d}" for i in range(63, 70)]
    with engine.begin() as conn:
        for order_no in old_order_nos:
            row = conn.execute(text("""
                SELECT o.id,
                       (SELECT COUNT(*) FROM receipts r JOIN order_items oi2 ON r.order_item_id=oi2.id WHERE oi2.order_id=o.id) AS receipt_count,
                       (SELECT COUNT(*) FROM payments p JOIN receipts r2 ON p.receipt_id=r2.id JOIN order_items oi3 ON r2.order_item_id=oi3.id WHERE oi3.order_id=o.id) AS payment_count
                FROM orders o
                WHERE o.order_no=:order_no AND o.legacy_import=1 AND o.is_cancelled=0
            """), {"order_no": order_no}).mappings().first()
            if row and int(row["receipt_count"] or 0) == 0 and int(row["payment_count"] or 0) == 0:
                conn.execute(text("UPDATE orders SET is_cancelled=1 WHERE id=:id"), {"id": row["id"]})

def _ensure_columns(engine: Engine) -> None:
    from sqlalchemy import inspect, text
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    wanted = {
        "vendors": {
            "bank_name": "VARCHAR(100)", "account_number": "VARCHAR(120)", "account_holder": "VARCHAR(150)",
        },
        "payments": {
            "bank_name": "VARCHAR(100)", "account_number": "VARCHAR(120)", "account_holder": "VARCHAR(150)",
        },
        "orders": {"source_label": "VARCHAR(160)"},
        "receipts": {
            "delivery_photo_url": "TEXT", "statement_url": "TEXT", "payable_amount_override": "INTEGER",
        },
    }
    with engine.begin() as conn:
        for table_name, cols in wanted.items():
            if table_name not in tables:
                continue
            existing = {c["name"] for c in inspector.get_columns(table_name)}
            for name, sql_type in cols.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {name} {sql_type}"))


def _backfill_vendor_payment_columns(engine: Engine) -> None:
    from sqlalchemy import text
    bank_names = "신한|국민|KB|우리|하나|농협|NH|기업|IBK|카카오뱅크|토스뱅크|새마을|우체국|SC|부산|대구|광주|전북|경남"
    with engine.begin() as conn:
        rows = conn.execute(text("SELECT id, payment_memo, bank_name, account_number, account_holder FROM vendors")).mappings().all()
        for row in rows:
            memo = (row.get("payment_memo") or "").strip()
            if not memo or row.get("account_number"):
                continue
            m = re.search(rf"({bank_names})\s*[:：]?\s*([0-9][0-9\- ]{{5,}})", memo, re.I)
            if not m:
                continue
            bank = m.group(1).strip()
            account = re.sub(r"\s+", "", m.group(2).strip())
            holder = memo[:m.start()].strip(" ()[]-/·") or None
            conn.execute(text(
                "UPDATE vendors SET bank_name=:bank, account_number=:account, account_holder=:holder WHERE id=:id"
            ), {"bank": bank, "account": account, "holder": holder, "id": row["id"]})


def init_db(engine: Engine, seed_path: Optional[str] = None) -> None:
    metadata.create_all(engine)
    _ensure_columns(engine)
    if seed_path and Path(seed_path).exists():
        seed_database(engine, seed_path)
    _repair_previous_reference_import(engine)
    _backfill_vendor_payment_columns(engine)
