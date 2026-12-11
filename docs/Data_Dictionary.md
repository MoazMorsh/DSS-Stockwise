# StockWise data dictionary

IDs and counts are SQLite INTEGER, labels and ISO dates are TEXT, and fractional decision measures are REAL. Monetary columns ending in `_cents` use integer EGP cents. All listed business fields are non-null except days_cover.

## Operational database

| Table | Key and fields | Meaning |
|---|---|---|
| Categories | PK id, unique name | Product grouping |
| Stores | PK id, name, city | Retail location |
| Suppliers | PK id, name, lead_days | Primary source and typical replenishment lead time in days |
| Products | PK id, unique sku, name, FK category_id and supplier_id, cost_cents, price_cents, safety_stock | Primary supplier, reference prices and buffer units |
| Inventory | Composite PK and FKs store_id + product_id, on_hand | Latest physical stock count per store/SKU |
| Sales | PK id, FK store_id, sold_on | One receipt with local business date |
| SaleItems | Composite PK and FKs sale_id + product_id, quantity, price_cents | Product line consolidated to receipt/SKU and actual selling price |
| PurchaseOrders | PK id, FK store_id and supplier_id, ordered_on, status | Example procurement document, Open / Received / Cancelled |
| PurchaseOrderItems | Composite PK and FKs order_id + product_id, quantity, cost_cents | Ordered product line and captured unit cost |

## Warehouse database

| Table | Key and fields | Meaning |
|---|---|---|
| DimDate | PK date_key, year, month, weekday | ISO date, ISO weekday where Monday=1 |
| DimProduct | PK product_key, unique sku, product, category | Flattened product and category |
| DimStore | PK store_key, store, city | Store location |
| DimSupplier | PK supplier_key, supplier, lead_days | Current supplier attributes |
| FactSales | PK sale_id + product_key, all four dimension FKs, quantity, revenue_cents | Receipt/SKU grain. Revenue is quantity × sale unit price |
| FactInventorySnapshot | PK date_key + store_key + product_key, supplier_key FK, on_hand, cost_cents | Dated stock count and cost per unit |
| FactReorderDecision | Same key pattern as inventory snapshot. daily_demand, days_cover (nullable), lead_days, safety_stock, coverage_days, reorder_point, target_level, suggested_qty, status, explanation | Dated base recommendation for one store/SKU. Thresholds are calculated before rounding final suggested units |
| ETLRun | PK id (always 1), loaded_at, as_of, sales_lines | Last successful ETL timestamp in UTC, data cutoff and reconciled line count |

Every fact joins directly to date, product, store and supplier. The supplier key records the product's primary supplier at extract time. No purchase-order history is treated as a sales measure. Inventory is additive across products or stores at one date. Stock cover, reorder point and daily demand require grain-aware aggregation, and days of cover should never be summed.
