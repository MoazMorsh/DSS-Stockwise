from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
import os
import sqlite3

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("STOCKWISE_DATA_DIR", ROOT / "data"))
AS_OF = date(2026, 11, 30)
OP_TABLES = ("Products", "Categories", "Stores", "Suppliers", "Inventory", "Sales",
             "SaleItems", "PurchaseOrders", "PurchaseOrderItems")
DW_TABLES = ("DimDate", "DimProduct", "DimStore", "DimSupplier", "FactSales",
             "FactInventorySnapshot", "FactReorderDecision", "ETLRun")


@contextmanager
def connect(path):
    conn = sqlite3.connect(path, timeout=30)
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def read(path, query, params=()):
    with connect(path) as conn:
        return pd.read_sql_query(query, conn, params=params)


def seed(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as conn:
        # Serialize first startup and create schema plus seed in one transaction.
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='Products'").fetchone():
            return
        for filename in ("operational.sql", "sample_inserts.sql"):
            buffer = ""
            for line in (ROOT / "sql" / filename).read_text().splitlines():
                buffer += line + "\n"
                if sqlite3.complete_statement(buffer):
                    conn.execute(buffer)
                    buffer = ""
        groups = [
            ["Basmati Rice", "Red Lentils", "Penne Pasta", "Tomato Passata", "Rolled Oats", "Chickpeas"],
            ["Sparkling Water", "Apple Juice", "Iced Tea", "Ground Coffee", "Green Tea", "Orange Juice"],
            ["Dish Soap", "Kitchen Towels", "Laundry Powder", "Glass Cleaner", "Trash Bags", "Sponges"],
            ["Hand Soap", "Toothpaste", "Shampoo", "Body Wash", "Cotton Pads", "Travel Toothbrush"],
        ]
        rng = np.random.default_rng(420)
        products = []
        for category, names in enumerate(groups, 1):
            for name in names:
                pid = len(products) + 1
                cost = int(rng.integers(15, 101)) * 100
                products.append((pid, f"SW-{pid:03}", name, category, category, cost,
                                 round(cost * 1.35), int(rng.integers(5, 18))))
        conn.executemany("INSERT INTO Products VALUES (?,?,?,?,?,?,?,?)", products)
        rates = rng.uniform(0.4, 4.8, 24)
        stores = (1.1, 0.8, 1.0)
        inventory = []
        for store_id, traffic in enumerate(stores, 1):
            for pid, *_ in products:
                units = round(rates[pid-1] * traffic * rng.uniform(1, 36))
                inventory.append((store_id, pid, units))
        inventory[0] = (1, 1, 0)
        inventory[-1] = (3, 24, 30)
        conn.executemany("INSERT INTO Inventory VALUES (?,?,?)", inventory)
        receipts, lines = [], []
        for offset in range(112):
            day = AS_OF - timedelta(days=111-offset)
            weekend = 1.28 if day.weekday() in (4, 5) else 1
            for store_id, traffic in enumerate(stores, 1):
                baskets = [[] for _ in range(32)]
                for pid, _, _, _, _, _, price, _ in products:
                    rate = rates[pid-1] * traffic * weekend
                    if pid == 24 and store_id == 3 and offset >= 82:
                        rate = 0
                    qty = int(rng.poisson(rate))
                    if qty == 0:
                        continue
                    line_count = min(qty, 32)
                    per_line, remainder = divmod(qty, line_count)
                    for position, index in enumerate(rng.choice(32, size=line_count, replace=False)):
                        baskets[index].append((pid, per_line + (position < remainder), price))
                for basket in baskets:
                    if basket:
                        sale_id = len(receipts) + 1
                        receipts.append((sale_id, store_id, day.isoformat()))
                        lines.extend((sale_id, *item) for item in basket)
        conn.executemany("INSERT INTO Sales VALUES (?,?,?)", receipts)
        conn.executemany("INSERT INTO SaleItems VALUES (?,?,?,?)", lines)
        for store in range(1, 4):
            for supplier in range(1, 5):
                order_id = (store-1)*4 + supplier
                conn.execute("INSERT INTO PurchaseOrders VALUES (?,?,?,?,?)",
                             (order_id, store, supplier, (AS_OF-timedelta(days=8)).isoformat(),
                              "Open" if supplier == 2 else "Received"))
                conn.executemany("INSERT INTO PurchaseOrderItems VALUES (?,?,?,?)",
                                 [(order_id, p[0], 24 + (p[0] % 3)*12, p[5])
                                  for p in products if p[4] == supplier][:3])


def update_inventory(path, store_id, product_id, units):
    if type(units) is not int or units < 0:
        raise ValueError("On-hand units must be a nonnegative integer.")
    with connect(path) as conn:
        result = conn.execute("UPDATE Inventory SET on_hand=? WHERE store_id=? AND product_id=?",
                              (units, store_id, product_id))
        if result.rowcount != 1:
            raise ValueError("Unknown store and product combination.")
