import sqlite3

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from stockwise.db import AS_OF, ROOT, connect, read, seed, update_inventory
from stockwise.decision import DEMAND_SQL, allocate, evaluate
from stockwise.etl import load


@pytest.fixture
def databases(tmp_path):
    op, wh = tmp_path/"op.sqlite", tmp_path/"wh.sqlite"
    seed(op)
    load(op, wh)
    return op, wh


def test_operational_seed_and_constraints(databases):
    op, _ = databases
    with connect(op) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("SELECT COUNT(DISTINCT sold_on) FROM Sales").fetchone() == (112,)
        assert conn.execute("SELECT COUNT(*) FROM Products").fetchone() == (24,)
        assert conn.execute("SELECT COUNT(*) FROM Stores").fetchone() == (3,)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO Inventory VALUES (999,1,5)")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE Inventory SET on_hand=-1")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO PurchaseOrderItems VALUES (1,9,3,100)")


def test_etl_repeat_refresh_and_reconcile(databases):
    op, wh = databases
    cutoff = AS_OF.isoformat()
    demand = read(op, DEMAND_SQL, (cutoff,cutoff))
    assert demand.sold_30.sum() == read(op, """
      SELECT SUM(quantity) AS units FROM SaleItems JOIN Sales ON Sales.id=SaleItems.sale_id
      WHERE sold_on BETWEEN date(?,'-29 days') AND ?""", (cutoff,cutoff)).units.iloc[0]
    expected = read(op, "SELECT COUNT(*) AS n,SUM(quantity*price_cents) AS revenue FROM SaleItems")
    for _ in range(2):
        assert load(op,wh) == expected.n.iloc[0]
        actual = read(wh,"SELECT COUNT(*) AS n,SUM(revenue_cents) AS revenue FROM FactSales")
        pd.testing.assert_frame_equal(actual,expected)
        for table in ("FactInventorySnapshot","FactReorderDecision"):
            assert read(wh,f"SELECT COUNT(*) AS n FROM {table}").n.iloc[0] == 72
        assert read(wh,"PRAGMA foreign_key_check").empty
    update_inventory(op,1,1,400)
    load(op,wh)
    assert read(wh,"SELECT on_hand FROM FactInventorySnapshot WHERE store_key=1 AND product_key=1").on_hand.iloc[0] == 400
    assert read(wh,"SELECT status FROM FactReorderDecision WHERE store_key=1 AND product_key=1").status.iloc[0] == "Healthy Stock"
    with connect(op) as conn:
        conn.execute("DELETE FROM Inventory WHERE store_id=1 AND product_id=1")
    with pytest.raises(ValueError,match="every store"):
        load(op,wh)
    assert read(wh,"SELECT COUNT(*) AS n FROM FactInventorySnapshot").n.iloc[0] == 72


def test_model_and_budget():
    inputs = pd.DataFrame([
        dict(store_id=1,product_id=1,sold_30=120,on_hand=18,cost_cents=100,lead_days=5,safety_stock=8),
        dict(store_id=1,product_id=2,sold_30=None,on_hand=1,cost_cents=50,lead_days=5,safety_stock=8),
        dict(store_id=2,product_id=1,sold_30=120,on_hand=60,cost_cents=100,lead_days=5,safety_stock=8),
    ])
    base = evaluate(inputs)
    assert base.loc[0,["daily_demand","days_cover","reorder_point","target_level","suggested_qty"]].tolist() == [4,4.5,28,84,66]
    assert base.status.tolist() == ["Reorder Now","Reorder Now","Monitor"]
    assert pd.isna(base.days_cover.iloc[1]) and base.suggested_qty.iloc[1] == 7
    assert evaluate(inputs,demand_change=25,lead_change=3,safety_change=5).reorder_point.iloc[0] == 53
    plan = allocate(base,550)
    assert plan.funded_qty.tolist() == [5,1]
    assert plan.spend_cents.sum() == 550
    assert allocate(base,0).funded_qty.sum() == 0
    assert evaluate(inputs,demand_change=-100,lead_change=-10,safety_change=-20).suggested_qty.sum() == 0
    with pytest.raises(ValueError,match="Missing"):
        evaluate(inputs.assign(cost_cents=None))


def test_app_pages_and_interactions(tmp_path, monkeypatch):
    from stockwise import etl
    monkeypatch.setattr(etl,"DATA",tmp_path)
    app = AppTest.from_file(str(ROOT/"app.py"),default_timeout=30).run()
    nav = app.radio(key="navigation")
    for choice in nav.options:
        app.radio(key="navigation").set_value(choice).run()
        assert not app.exception, (choice,app.exception)
    app.number_input[0].set_value(200)
    next(button for button in app.button if button.label=="Save inventory").click().run()
    assert not app.exception
    assert "Saved 200" in app.success[0].value
    next(button for button in app.button if button.label=="Run ETL now").click().run()
    assert not app.exception
    assert "ETL completed" in app.success[0].value
    stored = read(tmp_path/"warehouse.sqlite","SELECT on_hand FROM FactInventorySnapshot WHERE store_key=1 AND product_key=1")
    assert stored.on_hand.iloc[0] == 200
    scenario = next(choice for choice in nav.options if "Simulator" in choice)
    app.radio(key="navigation").set_value(scenario).run()
    app.number_input[0].set_value(0)
    app.slider[0].set_value(-100).run()
    assert not app.exception
    assert app.dataframe[0].value.loc[1,"Spend (EGP)"] == 0
    analytics = next(choice for choice in nav.options if "Sales Analytics" in choice)
    app.radio(key="navigation").set_value(analytics).run()
    app.selectbox[0].set_value("Maadi").run()
    assert not app.exception
    assert len(app.get("plotly_chart")) == 2
