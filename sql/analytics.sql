-- Run against data/warehouse.sqlite. Revenue measures are stored in EGP cents.
SELECT d.year,d.month,s.store,SUM(f.quantity) AS units,SUM(f.revenue_cents)/100.0 AS revenue_egp
FROM FactSales f JOIN DimDate d USING(date_key) JOIN DimStore s USING(store_key)
GROUP BY d.year,d.month,s.store ORDER BY d.year,d.month,s.store;

-- Filter to one date before summing inventory (semi-additive across time).
SELECT s.store,SUM(f.on_hand * f.cost_cents)/100.0 AS inventory_cost_egp
FROM FactInventorySnapshot f JOIN DimStore s USING(store_key)
WHERE f.date_key=(SELECT MAX(date_key) FROM FactInventorySnapshot)
GROUP BY s.store ORDER BY inventory_cost_egp DESC;

SELECT s.store,p.sku,p.product,u.supplier,r.daily_demand,r.days_cover,r.reorder_point,r.suggested_qty
FROM FactReorderDecision r JOIN DimStore s USING(store_key)
JOIN DimProduct p USING(product_key) JOIN DimSupplier u USING(supplier_key)
WHERE r.date_key=(SELECT MAX(date_key) FROM FactReorderDecision) AND r.status='Reorder Now'
ORDER BY r.days_cover IS NULL,r.days_cover-r.lead_days,r.days_cover,r.store_key,r.product_key;
