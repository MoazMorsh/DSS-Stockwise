"""Run with python -m stockwise.etl. All warehouse data loads in one transaction."""
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

import pandas as pd

from .db import AS_OF, DATA, ROOT, connect, seed
from .decision import DEMAND_SQL, evaluate


def upsert(conn, table, columns, rows):
    names = ",".join(columns)
    placeholders = ",".join("?" for _ in columns)
    updates = ",".join(f"{column}=excluded.{column}" for column in columns)
    conn.executemany(f"INSERT INTO {table} ({names}) VALUES ({placeholders}) "
                     f"ON CONFLICT DO UPDATE SET {updates}", rows)


def load(op: Path, wh: Path, as_of=AS_OF):
    cutoff = as_of.isoformat()
    wh.parent.mkdir(parents=True, exist_ok=True)
    try:
        with connect(wh) as target:
            target.executescript((ROOT / "sql/warehouse.sql").read_text())
            # Serialize ETL runs before extraction so an older extract cannot
            # overwrite a newer snapshot after waiting for the warehouse lock.
            target.execute("BEGIN IMMEDIATE")
            with connect(op) as source:
                source.execute("BEGIN")
                if source.execute("PRAGMA foreign_key_check").fetchone():
                    raise ValueError("Operational foreign key validation failed.")
                inputs = pd.read_sql_query(DEMAND_SQL, source, params=(cutoff, cutoff))
                expected = source.execute("SELECT (SELECT COUNT(*) FROM Stores)*(SELECT COUNT(*) FROM Products)").fetchone()[0]
                if len(inputs) != expected:
                    raise ValueError("Inventory must contain every store and product combination.")
                stores = source.execute("SELECT id,name,city FROM Stores").fetchall()
                suppliers = source.execute("SELECT id,name,lead_days FROM Suppliers").fetchall()
                products = source.execute("SELECT p.id,p.sku,p.name,c.name FROM Products p JOIN Categories c ON c.id=p.category_id").fetchall()
                sales = source.execute("""
                    SELECT s.id,s.sold_on,l.product_id,s.store_id,p.supplier_id,l.quantity,l.quantity*l.price_cents
                    FROM Sales s JOIN SaleItems l ON l.sale_id=s.id JOIN Products p ON p.id=l.product_id
                    WHERE s.sold_on<=? """, (cutoff,)).fetchall()
            decisions = evaluate(inputs)
            dates = sorted({row[1] for row in sales} | {cutoff})
            calendar = [(d.date().isoformat(), d.year, d.month, d.isoweekday()) for d in pd.to_datetime(dates)]
            keys = ("date_key", "product_key", "store_key", "supplier_key")
            decision_fields = ("daily_demand", "days_cover", "lead_days", "safety_stock", "coverage_days",
                               "reorder_point", "target_level", "suggested_qty", "status", "explanation")
            upsert(target, "DimDate", ("date_key","year","month","weekday"), calendar)
            upsert(target, "DimProduct", ("product_key","sku","product","category"), products)
            upsert(target, "DimStore", ("store_key","store","city"), stores)
            upsert(target, "DimSupplier", ("supplier_key","supplier","lead_days"), suppliers)
            target.execute("DELETE FROM FactSales")
            upsert(target, "FactSales", ("sale_id", *keys, "quantity", "revenue_cents"), sales)
            for table, fields in (("FactInventorySnapshot", ("on_hand","cost_cents")),
                                  ("FactReorderDecision", decision_fields)):
                target.execute(f"DELETE FROM {table} WHERE date_key=?", (cutoff,))
                columns = ["product_id","store_id","supplier_id",*fields]
                upsert(target, table, (*keys,*fields),
                       ((cutoff,*row) for row in decisions[columns].itertuples(index=False, name=None)))
            actual = target.execute("SELECT COUNT(*), COALESCE(SUM(revenue_cents),0) FROM FactSales").fetchone()
            if actual != (len(sales), sum(row[-1] for row in sales)) or target.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("Warehouse reconciliation failed.")
            upsert(target, "ETLRun", ("id","loaded_at","as_of","sales_lines"),
                   [(1, datetime.now(timezone.utc).isoformat(timespec="seconds"), cutoff, len(sales))])
    except sqlite3.Error as error:
        raise ValueError(f"Warehouse load failed: {error}") from error
    return len(sales)


def initialize():
    op, wh = DATA / "operations.sqlite", DATA / "warehouse.sqlite"
    seed(op)
    with connect(wh) as conn:
        has_run = conn.execute("SELECT 1 FROM sqlite_master WHERE name='ETLRun'").fetchone()
        initialized = has_run and conn.execute("SELECT 1 FROM ETLRun WHERE id=1").fetchone()
    if not initialized:
        load(op, wh)
    return op, wh


if __name__ == "__main__":
    operational, warehouse = DATA / "operations.sqlite", DATA / "warehouse.sqlite"
    seed(operational)
    print(f"Loaded {load(operational, warehouse):,} sales lines as of {AS_OF}.")
