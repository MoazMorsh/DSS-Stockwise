"""Deterministic inventory policy and budget-constrained purchasing."""
import math

import numpy as np
import pandas as pd

COVERAGE = 14
DEFAULT_BUDGET = 25_000
STATUSES = ("Reorder Now", "Monitor", "Healthy Stock")

DEMAND_SQL = """
WITH demand AS (
  SELECT s.store_id, l.product_id, SUM(l.quantity) AS sold_30
  FROM SaleItems l JOIN Sales s ON s.id=l.sale_id
  WHERE s.sold_on BETWEEN date(?, '-29 days') AND ?
  GROUP BY s.store_id,l.product_id
)
SELECT i.store_id, i.product_id, p.supplier_id, st.name AS store, p.sku,
       p.name AS product, c.name AS category, f.name AS supplier, i.on_hand,
       p.cost_cents, f.lead_days, p.safety_stock, COALESCE(d.sold_30,0) AS sold_30
FROM Inventory i
JOIN Products p ON p.id=i.product_id JOIN Stores st ON st.id=i.store_id
JOIN Suppliers f ON f.id=p.supplier_id JOIN Categories c ON c.id=p.category_id
LEFT JOIN demand d ON d.store_id=i.store_id AND d.product_id=i.product_id
ORDER BY i.store_id,i.product_id
"""


def evaluate(inputs, demand_change=0, lead_change=0, safety_change=0, coverage=COVERAGE):
    if not math.isfinite(demand_change) or demand_change < -100 or coverage < 0:
        raise ValueError("Demand change must be at least −100% and coverage nonnegative.")
    rows = inputs.copy()
    rows["daily_demand"] = rows["sold_30"].fillna(0).clip(lower=0) / 30 * (1 + demand_change/100)
    for column in ("lead_days", "safety_stock", "on_hand", "cost_cents"):
        if rows[column].isna().any():
            raise ValueError(f"Missing {column}. Correct the operational record before planning.")
    rows["lead_days"] = (rows.lead_days + lead_change).clip(lower=1)
    rows["safety_stock"] = (rows.safety_stock + safety_change).clip(lower=0)
    rows["coverage_days"] = coverage
    demand = rows.daily_demand
    rows["days_cover"] = rows.on_hand / demand.where(demand > 0)
    rows["reorder_point"] = demand * rows.lead_days + rows.safety_stock
    rows["target_level"] = demand * (rows.lead_days + coverage) + rows.safety_stock
    rows["suggested_qty"] = np.ceil((rows.target_level - rows.on_hand).clip(lower=0).round(10)).astype(int)
    urgent = rows.on_hand <= rows.reorder_point
    watch = rows.on_hand < rows.target_level
    rows["status"] = np.select([urgent, watch], STATUSES[:2], default=STATUSES[2])
    rows["explanation"] = [explain(row) for row in rows.itertuples()]
    return rows


def explain(row):
    if row.status == STATUSES[0]:
        threshold = f"at or below the {row.reorder_point:.2f}-unit reorder point"
    elif row.status == STATUSES[1]:
        threshold = f"above the {row.reorder_point:.2f}-unit reorder point but below the {row.target_level:.2f}-unit target"
    else:
        threshold = f"at or above the {row.target_level:.2f}-unit target"
    demand = (f"At {row.daily_demand:.2f} units/day, cover is {row.days_cover:.1f} days."
              if row.daily_demand > 0 else "Zero observed or scenario-adjusted demand. Safety stock drives the threshold.")
    return f"{row.on_hand} units on hand, {threshold}. {demand}"


def allocate(decisions, budget_cents):
    if type(budget_cents) is not int or budget_cents < 0:
        raise ValueError("Budget must be a nonnegative integer in cents.")
    if (decisions.cost_cents <= 0).any():
        raise ValueError("Unit purchasing costs must be positive.")
    plan = decisions.loc[(decisions.status == STATUSES[0]) & (decisions.suggested_qty > 0)].copy()
    plan["lead_gap"] = plan.days_cover - plan.lead_days
    plan = plan.sort_values(["lead_gap", "days_cover", "store_id", "product_id"], na_position="last")
    remaining = budget_cents
    quantities = []
    for row in plan.itertuples():
        quantity = min(row.suggested_qty, remaining // row.cost_cents)
        remaining -= quantity * row.cost_cents
        quantities.append(quantity)
    plan["funded_qty"] = pd.Series(quantities, index=plan.index, dtype=int)
    plan["unfunded_qty"] = plan.suggested_qty - plan.funded_qty
    plan["spend_cents"] = plan.funded_qty * plan.cost_cents
    return plan.drop(columns="lead_gap")
