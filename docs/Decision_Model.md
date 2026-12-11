# Decision model

The decision date is 30 November 2026. The trailing window is inclusive from 1 to 30 November. Days with no sales still count in the denominator. Each row represents one SKU at one store.

| Calculation | Rule |
|---|---|
| Average daily demand | Units sold over trailing 30 days ÷ 30, with a scenario multiplier when selected |
| Days of cover | On hand ÷ average daily demand. Undefined at zero demand |
| Reorder point | Daily demand × lead days + safety units |
| Target level | Daily demand × (lead days + 14 coverage days) + safety units |
| Suggested order | Round up max(0, target level − on hand) to a whole unit |
| Reorder Now | On hand ≤ reorder point |
| Monitor | Above reorder point and below target |
| Healthy Stock | All other rows |

For 120 units sold, 18 units on hand, five lead days and eight safety units, daily demand is 4, cover is 4.5 days, reorder point is 28, target is 84 and suggested order is 66 units. The item is Reorder Now because 18 ≤ 28.

With zero sales, the reorder point and target equal safety stock. Below safety stock, replenish the gap. At exactly safety stock, the policy flags Reorder Now with zero suggested units. The allocator skips zero-quantity lines. A missing sales aggregate means no observed sales and becomes zero. Required operational inputs such as lead time, stock and cost must be present. The engine raises an error if they are missing. Scenario lead time is floored at one day. Scenario safety stock is floored at zero.

## Purchasing priority

1. Select urgent store/SKU pairs with a positive suggested order.
2. Sort by days of stock cover minus lead time (ascending), then days of cover, store ID, and product ID. Undefined cover sorts last.
3. Allocate the smaller of suggested units and remaining budget divided by unit cost, floored to an integer.
4. Subtract exact integer cents spent and continue. A later item can still receive funds if its unit cost fits the remainder.

The budget is a shared limit across all locations. A lower budget may leave stockout risks unaddressed. The rule is deterministic and explainable but does not optimize total profit, units purchased or service level. Scenario rows are recalculated from live on-hand values and shown alongside the base. Only the base policy is materialized in the warehouse.
