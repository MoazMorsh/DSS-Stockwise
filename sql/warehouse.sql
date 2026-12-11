PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS DimDate(date_key TEXT PRIMARY KEY NOT NULL, year INTEGER NOT NULL, month INTEGER NOT NULL, weekday INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS DimProduct(product_key INTEGER PRIMARY KEY, sku TEXT NOT NULL UNIQUE, product TEXT NOT NULL, category TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS DimStore(store_key INTEGER PRIMARY KEY, store TEXT NOT NULL, city TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS DimSupplier(supplier_key INTEGER PRIMARY KEY, supplier TEXT NOT NULL, lead_days INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS FactSales(
 sale_id INTEGER NOT NULL, date_key TEXT NOT NULL REFERENCES DimDate, product_key INTEGER NOT NULL REFERENCES DimProduct, store_key INTEGER NOT NULL REFERENCES DimStore, supplier_key INTEGER NOT NULL REFERENCES DimSupplier,
 quantity INTEGER NOT NULL CHECK(quantity>0), revenue_cents INTEGER NOT NULL CHECK(revenue_cents>0), PRIMARY KEY(sale_id,product_key));
CREATE TABLE IF NOT EXISTS FactInventorySnapshot(
 date_key TEXT NOT NULL REFERENCES DimDate, product_key INTEGER NOT NULL REFERENCES DimProduct, store_key INTEGER NOT NULL REFERENCES DimStore, supplier_key INTEGER NOT NULL REFERENCES DimSupplier,
 on_hand INTEGER NOT NULL CHECK(on_hand>=0), cost_cents INTEGER NOT NULL CHECK(cost_cents>0), PRIMARY KEY(date_key,store_key,product_key));
CREATE TABLE IF NOT EXISTS FactReorderDecision(
 date_key TEXT NOT NULL REFERENCES DimDate, product_key INTEGER NOT NULL REFERENCES DimProduct, store_key INTEGER NOT NULL REFERENCES DimStore, supplier_key INTEGER NOT NULL REFERENCES DimSupplier,
 daily_demand REAL NOT NULL CHECK(daily_demand>=0), days_cover REAL, lead_days INTEGER NOT NULL, safety_stock INTEGER NOT NULL, coverage_days INTEGER NOT NULL, reorder_point REAL NOT NULL, target_level REAL NOT NULL, suggested_qty INTEGER NOT NULL CHECK(suggested_qty>=0), status TEXT NOT NULL CHECK(status IN ('Reorder Now','Monitor','Healthy Stock')), explanation TEXT NOT NULL,
 PRIMARY KEY(date_key,store_key,product_key));
CREATE TABLE IF NOT EXISTS ETLRun(id INTEGER PRIMARY KEY CHECK(id=1), loaded_at TEXT NOT NULL, as_of TEXT NOT NULL, sales_lines INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS sales_date ON FactSales(date_key);
