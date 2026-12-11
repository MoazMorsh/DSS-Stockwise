PRAGMA foreign_keys=ON;
CREATE TABLE Categories(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE Stores(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, city TEXT NOT NULL);
CREATE TABLE Suppliers(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, lead_days INTEGER NOT NULL CHECK(lead_days BETWEEN 1 AND 90));
CREATE TABLE Products(id INTEGER PRIMARY KEY, sku TEXT NOT NULL UNIQUE, name TEXT NOT NULL, category_id INTEGER NOT NULL REFERENCES Categories, supplier_id INTEGER NOT NULL REFERENCES Suppliers, cost_cents INTEGER NOT NULL CHECK(cost_cents>0), price_cents INTEGER NOT NULL CHECK(price_cents>=cost_cents), safety_stock INTEGER NOT NULL CHECK(safety_stock>=0));
CREATE TABLE Inventory(store_id INTEGER REFERENCES Stores NOT NULL, product_id INTEGER REFERENCES Products NOT NULL, on_hand INTEGER NOT NULL CHECK(typeof(on_hand)='integer' AND on_hand>=0), PRIMARY KEY(store_id, product_id));
CREATE TABLE Sales(id INTEGER PRIMARY KEY, store_id INTEGER NOT NULL REFERENCES Stores, sold_on TEXT NOT NULL CHECK(date(sold_on,'+0 days') IS sold_on));
CREATE TABLE SaleItems(sale_id INTEGER REFERENCES Sales NOT NULL, product_id INTEGER REFERENCES Products NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0), price_cents INTEGER NOT NULL CHECK(price_cents>0), PRIMARY KEY(sale_id,product_id));
CREATE TABLE PurchaseOrders(id INTEGER PRIMARY KEY, store_id INTEGER NOT NULL REFERENCES Stores, supplier_id INTEGER NOT NULL REFERENCES Suppliers, ordered_on TEXT NOT NULL CHECK(date(ordered_on,'+0 days') IS ordered_on), status TEXT NOT NULL CHECK(status IN ('Open','Received','Cancelled')));
CREATE TABLE PurchaseOrderItems(order_id INTEGER REFERENCES PurchaseOrders NOT NULL, product_id INTEGER REFERENCES Products NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0), cost_cents INTEGER NOT NULL CHECK(cost_cents>0), PRIMARY KEY(order_id,product_id));
CREATE TRIGGER order_supplier_insert BEFORE INSERT ON PurchaseOrderItems
WHEN (SELECT supplier_id FROM Products WHERE id=NEW.product_id) != (SELECT supplier_id FROM PurchaseOrders WHERE id=NEW.order_id)
BEGIN SELECT RAISE(ABORT,'Product supplier must match order supplier'); END;
CREATE INDEX sales_date ON Sales(sold_on);
CREATE TRIGGER order_supplier_line_update BEFORE UPDATE OF order_id, product_id ON PurchaseOrderItems
WHEN (SELECT supplier_id FROM Products WHERE id=NEW.product_id) != (SELECT supplier_id FROM PurchaseOrders WHERE id=NEW.order_id)
BEGIN SELECT RAISE(ABORT,'Product supplier must match order supplier'); END;
CREATE TRIGGER order_supplier_header_update BEFORE UPDATE OF supplier_id ON PurchaseOrders
WHEN EXISTS (SELECT 1 FROM PurchaseOrderItems i JOIN Products p ON p.id=i.product_id
             WHERE i.order_id=OLD.id AND p.supplier_id<>NEW.supplier_id)
BEGIN SELECT RAISE(ABORT,'Order supplier must match all product suppliers'); END;
CREATE TRIGGER order_supplier_product_update BEFORE UPDATE OF supplier_id ON Products
WHEN EXISTS (SELECT 1 FROM PurchaseOrderItems i JOIN PurchaseOrders o ON o.id=i.order_id
             WHERE i.product_id=OLD.id AND o.supplier_id<>NEW.supplier_id)
BEGIN SELECT RAISE(ABORT,'Product supplier must match existing order suppliers'); END;
