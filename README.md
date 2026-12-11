# StockWise
**Retail Inventory & Replenishment Decision Support System**

StockWise helps retail managers track sales, find stockout risks, calculate reorder quantities, and prioritize purchases when funds are limited. This standalone Master's-level academic DSS uses fictional Egyptian retail data.

## Run locally

From the project root with Python 3.11 or 3.12:

```bash
python -m venv .venv
# macOS / Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

The first launch seeds `data/operations.sqlite` and loads `data/warehouse.sqlite`. The seed is deterministic and only runs on a new operational database. To start an independent demo without losing existing edits, set `STOCKWISE_DATA_DIR` to a new directory before launching. The included database copies are ready for desktop SQLite inspection. Git ignores runtime database copies so a fresh deployment builds its own.

## Demonstration route

1. Open **Executive Dashboard** and review warehouse sales and live stock risks.
2. Open **Inventory Health** and inspect Maadi's Basmati Rice. The seed puts its stock at zero.
3. Open **Reorder Recommendations** and lower the budget. Observe which lines are partly funded or unfunded.
4. Open **What-if Decision Simulator**. Defaults are +25% demand, +3 lead days, +5 safety units, and a 15,000 EGP budget. The base purchasing budget is 25,000 EGP.
5. Open **Database & Data Warehouse Explorer**. Change a stock count and inspect the operational Inventory table. Run ETL and inspect the dated warehouse facts.

## Architecture and data

```text
Operational SQLite ── Python ETL ──▶ Independent warehouse SQLite ──▶ Sales analytics
        │                               ▲
        └──▶ Live decision engine ─────┘  Base policy snapshot during ETL
                          └──▶ In-memory scenarios and purchasing plans
```

Three stores, 24 products, four suppliers and 112 days of transactions (11 August–30 November 2026). The fixed demo cutoff, 30 November 2026, keeps rolling demand and snapshots reproducible. Current stock is a seeded point-in-time count. The system does not reconstruct inventory history from sales or purchase orders. Purchase orders are inspectable operational examples. Outstanding receipts are excluded from the gross on-hand model.

| Fact | Grain | Measures |
|---|---|---|
| FactSales | One row per sale receipt × product | Sold units, revenue in EGP cents |
| FactInventorySnapshot | One row per cutoff date × store × product | On-hand units, unit cost in EGP cents |
| FactReorderDecision | One base-policy decision per cutoff date × store × product | Demand, cover, lead time, thresholds, suggested quantity, recommendation |

Dimension keys reuse stable operational IDs, with an ISO date key. Product categories are flattened into DimProduct. Dimensions use Type 1 updates. Snapshot facts retain measures for previously loaded dates, while dimension labels reflect the latest source values. The demo writes only its single cutoff snapshot. Allocation and what-if runs are session calculations.

### Run ETL and tests

```bash
python -m stockwise.etl
python -m pip install pytest
python -m pytest -q
python build_presentation.py
```

ETL reads a consistent operational transaction, validates relationships and inventory coverage, calculates base decisions, then loads the warehouse in a transaction. Sales are refreshed through the cutoff. Snapshots for the same date are replaced. Repeat loads preserve fact counts and keys. The load commits only after warehouse FK and sales revenue reconciliation pass. Runtime stock edits remain in the operational database until ETL is requested.

### Repository map

- `app.py` — Streamlit pages, filters, stock edits and scenario controls
- `stockwise/` — database, deterministic seed, decision engine, ETL and styles
- `sql/` — schemas, reference inserts and analytical SQL
- `docs/` — ERD, star schema, data dictionary and model explanation
- `tests/` — schema, ETL, formula, budget and page/interaction checks
- `build_presentation.py` — reproducible 12-slide PowerPoint generation

### GitHub and Streamlit Community Cloud

1. Create a GitHub repository and upload the contents of this directory. Keep `app.py` and `requirements.txt` at repository root.
2. In Streamlit Community Cloud choose **Create app**, select the repository and branch, then enter `app.py` as the entry point. Choose Python 3.12 in advanced settings if offered.
3. Deploy. Startup builds missing databases from the checked-in SQL and Python seed. No secrets or paid API keys are required.
4. Local SQLite writes are shared among sessions on the same instance and may be temporary on free cloud hosting. A reboot or redeploy can restore the seeded demo if the files disappear. Use local deployment for persistent individual assessment or export the plan CSV before resetting.

### Scope

The system combines data-driven analytics with a transparent model-driven inventory policy. Historical sales proxy demand, which can understate demand during stockouts. The policy assumes constant average demand, known lead times, flat unit costs and partial purchases. It excludes in-transit inventory, supplier minimums, order consolidation and service-level forecasting. The budget ranking is a heuristic without a guarantee of global optimality.
