from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from stockwise.db import AS_OF, ROOT, OP_TABLES, DW_TABLES, read, update_inventory
from stockwise.decision import DEFAULT_BUDGET, DEMAND_SQL, STATUSES, allocate, evaluate
from stockwise.etl import initialize, load

st.set_page_config(page_title="StockWise | Retail Decisions", page_icon="📦", layout="wide")
st.markdown(f"<style>{(ROOT/'stockwise/style.css').read_text()}</style>", unsafe_allow_html=True)

PAGES = {
    "⌂  Home": "Home",
    "◈  Executive Dashboard": "Executive Dashboard",
    "↗  Sales Analytics": "Sales Analytics",
    "▤  Inventory Health": "Inventory Health",
    "◎  Reorder Recommendations": "Reorder Recommendations",
    "⟷  What-if Decision Simulator": "What-if Decision Simulator",
    "▦  Database & Data Warehouse Explorer": "Database & Data Warehouse Explorer",
}
PURPLE, MINT, AMBER, CORAL = "#6558F5", "#16BBA5", "#FFB547", "#FF6678"
STATUS_COLORS = dict(zip(STATUSES, (CORAL, AMBER, MINT)))
LABELS = {
    "store": "Store", "sku": "SKU", "product": "Product", "category": "Category",
    "supplier": "Supplier", "on_hand": "On hand", "cost_cents": "Unit cost (EGP)",
    "sold_30": "Units sold · 30 days", "daily_demand": "Units/day", "lead_days": "Lead time · days",
    "days_cover": "Days of cover", "safety_stock": "Safety units", "reorder_point": "Reorder point",
    "target_level": "Target units", "suggested_qty": "Suggested units", "status": "Status",
    "explanation": "Reason", "funded_qty": "Funded units", "unfunded_qty": "Unfunded units",
    "spend_cents": "Spend (EGP)",
}
RISK_COLUMNS = ["store","sku","product","status","on_hand","daily_demand","days_cover",
                "lead_days","safety_stock","reorder_point","target_level","suggested_qty","explanation"]
PLAN_COLUMNS = ["store","sku","product","cost_cents","suggested_qty","funded_qty","unfunded_qty","spend_cents"]


def hero(title, description, eyebrow="STOCKWISE  /  RETAIL INTELLIGENCE"):
    st.markdown(f'<div class="hero"><div class="eyebrow">{escape(eyebrow)}</div>'
                f'<h1>{escape(title)}</h1><p>{escape(description)}</p></div>', unsafe_allow_html=True)


def cards(*items):
    html = "".join(f'<div class="kpi" style="--accent:{color}"><span>{escape(label)}</span>'
                   f'<strong>{escape(str(value))}</strong><small>{escape(detail)}</small></div>'
                   for (label, value, detail), color in zip(items, (PURPLE,MINT,CORAL,AMBER)))
    st.markdown(f'<div class="cards">{html}</div>', unsafe_allow_html=True)


def money(cents):
    return f"EGP {cents/100:,.2f}"


def risk_count(rows):
    return int(rows.status.eq(STATUSES[0]).sum())


def pills(rows):
    html = "".join(f'<span class="pill" style="background:{color}42">{status} · '
                   f'{int(rows.status.eq(status).sum())}</span>' for status,color in STATUS_COLORS.items())
    st.markdown(f'<div class="pills">{html}</div>', unsafe_allow_html=True)


def table(rows, columns):
    display = rows[columns].copy()
    for column in ("cost_cents","spend_cents"):
        if column in display:
            display[column] /= 100
    display = display.round(2).rename(columns=LABELS)
    style = display.style
    if "Status" in display:
        style = style.map(lambda value: f"background-color: {STATUS_COLORS[value]}55; color: #101B3B",
                          subset=["Status"])
    st.dataframe(style, hide_index=True, width="stretch")


def chart(fig, height=315):
    fig.update_layout(height=height, paper_bgcolor="white", plot_bgcolor="white",
                      font=dict(color="#101B3B", family="Arial"),
                      margin=dict(l=35,r=25,t=46 if fig.layout.showlegend is not False else 20,b=45), legend_title_text="",
                      legend=dict(orientation="h",y=1.05,yanchor="bottom",x=0))
    fig.update_yaxes(gridcolor="#e8ebf5", zerolinecolor="#e8ebf5")
    st.plotly_chart(fig, width="stretch", config={"displaylogo":False})


def sales_summary(where="", params=()):
    return read(wh, f"""
        SELECT f.date_key AS day, p.category, s.store, SUM(f.quantity) AS units,
               SUM(f.revenue_cents)/100.0 AS revenue
        FROM FactSales f JOIN DimProduct p USING(product_key) JOIN DimStore s USING(store_key)
        {where} GROUP BY f.date_key,p.category,s.store ORDER BY f.date_key
    """, params)


def latest_inventory():
    return read(op, DEMAND_SQL, (AS_OF.isoformat(),AS_OF.isoformat()))


op, wh = initialize()
with st.sidebar:
    st.markdown('<div class="brand"><span class="mark">◈</span>StockWise</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-note">Inventory & replenishment</div>', unsafe_allow_html=True)
    page = PAGES[st.radio("Navigation", list(PAGES), label_visibility="collapsed", key="navigation")]
    st.markdown(f'<div class="sidebar-note">● &nbsp; Synthetic retail data<br>Data cutoff &nbsp; {AS_OF:%d %b %Y}</div>', unsafe_allow_html=True)

inputs = latest_inventory()
base = evaluate(inputs)
if page == "Home":
    hero("Know what to reorder, and when.",
         "A retail decision support system for inventory risk, replenishment and purchasing across three stores.")
    cards(("Stores",inputs.store.nunique(),"Retail locations"),
          ("Products",inputs.sku.nunique(),"Active items"),
          ("Reorder now",risk_count(base),"Store × product pairs"),
          ("Units on hand",f"{inputs.on_hand.sum():,}","Across all locations"))
    st.subheader("Make a replenishment decision")
    for title, detail in (
        ("1. Check inventory health", "Review stock cover, lead times and reorder points across the three stores."),
        ("2. Fund the most urgent orders", "Set a shared purchasing budget and see which suggested quantities it covers."),
        ("3. Test a disruption", "Change demand, supplier lead time and safety stock. Compare the scenario with the base case."),
    ):
        with st.container(border=True):
            st.markdown(f"**{title}**")
            st.write(detail)
    st.caption("All stores, suppliers, products and transactions form a fictional academic dataset. Prices are in EGP.")
elif page == "Executive Dashboard":
    hero(page,"Review historical sales and take action on live inventory risks.")
    sales = sales_summary()
    plan = allocate(base, DEFAULT_BUDGET*100)
    cards(("Sales revenue",f"EGP {sales.revenue.sum()/1_000_000:.2f}M",
            f"{money(round(sales.revenue.sum()*100))} · 112 days"),
          ("Inventory at cost",money(int((inputs.on_hand*inputs.cost_cents).sum())),"Current operational stock"),
          ("Reorder now",risk_count(base),"Urgent store × product pairs"),
          ("Default plan spend",money(int(plan.spend_cents.sum())),f"EGP {DEFAULT_BUDGET:,} purchasing limit"))
    left,right = st.columns([3,2])
    with left:
        st.subheader("Weekly revenue")
        weekly = sales.assign(week=pd.to_datetime(sales.day).dt.to_period("W-MON").dt.start_time)
        weekly = weekly.groupby("week",as_index=False).revenue.sum()
        chart(px.area(weekly,x="week",y="revenue",color_discrete_sequence=[PURPLE],
                      labels={"week":"Week starting","revenue":"Revenue (EGP)"}))
    with right:
        st.subheader("Stock health by store")
        health = base.groupby(["store","status"]).size().reset_index(name="Items")
        chart(px.bar(health,x="store",y="Items",color="status",color_discrete_map=STATUS_COLORS,
                     labels={"store":"Store"}))
    st.subheader("Highest replenishment priorities")
    table(plan.head(5), PLAN_COLUMNS)
elif page == "Sales Analytics":
    hero(page,"Filter warehouse sales by date, store and category.")
    start = read(wh,"SELECT MIN(date_key) AS start FROM FactSales").iloc[0,0]
    left,middle,right = st.columns([2,1,1])
    with left:
        period = st.date_input("Sales period", (pd.Timestamp(start).date(),AS_OF),
                               min_value=pd.Timestamp(start).date(),max_value=AS_OF)
    with middle:
        store = st.selectbox("Store",["All stores",*inputs.store.unique()])
    with right:
        category = st.selectbox("Category",["All categories",*inputs.category.unique()])
    if len(period) != 2:
        st.info("Choose an end date to show results.")
    else:
        sales = sales_summary("WHERE f.date_key BETWEEN ? AND ? AND (?='All stores' OR s.store=?) "
                              "AND (?='All categories' OR p.category=?)",
                              (*map(str,period),store,store,category,category))
        cards(("Revenue",money(round(sales.revenue.sum()*100)),"Selected filters"),
              ("Units sold",f"{sales.units.sum():,}","Selected filters"))
        if sales.empty:
            st.info("No sales match this selection.")
        else:
            st.subheader("Daily sales revenue")
            chart(px.line(sales.groupby(["day","store"],as_index=False).revenue.sum(),x="day",y="revenue",
                          color="store",color_discrete_sequence=[PURPLE,MINT,CORAL],
                          labels={"day":"Date","revenue":"Revenue (EGP)","store":"Store"}))
            st.subheader("Units sold by category")
            chart(px.bar(sales.groupby("category",as_index=False).units.sum().sort_values("units"),
                         x="units",y="category",orientation="h",color_discrete_sequence=[MINT],
                         labels={"units":"Units sold","category":"Category"}))
elif page == "Inventory Health":
    hero(page,"Find stockouts and compare days of cover with supplier lead time.")
    left,right = st.columns(2)
    with left:
        store = st.selectbox("Store",["All stores",*inputs.store.unique()])
    with right:
        status = st.selectbox("Recommendation status",["All statuses",*STATUSES])
    rows = base
    if store != "All stores":
        rows = rows.loc[rows.store == store]
    pills(rows)
    if status != "All statuses":
        rows = rows.loc[rows.status == status]
    cards(("Store × product pairs",len(rows),"Selected filters"),
          ("Stockouts",int(rows.on_hand.eq(0).sum()),"Zero units on hand"))
    plotted = rows.dropna(subset=["days_cover"])
    if not plotted.empty:
        chart(px.scatter(plotted,x="lead_days",y="days_cover",color="status",hover_name="product",
                         hover_data=["store","on_hand"],color_discrete_map=STATUS_COLORS,
                         labels={"lead_days":"Supplier lead time (days)","days_cover":"Days of stock cover"}))
    st.caption("Zero-demand rows appear in the table with blank stock cover.")
    table(rows.sort_values(["days_cover","store","sku"]), RISK_COLUMNS)
elif page == "Reorder Recommendations":
    hero(page,"See which items need an order now and what a shared budget can fund.")
    budget = st.number_input("Purchasing budget (EGP)",min_value=0,max_value=10_000_000,value=DEFAULT_BUDGET,step=1000)
    plan = allocate(base,budget*100)
    cards(("Urgent items",risk_count(base),"Store × product pairs"),
          ("Plan spend",money(int(plan.spend_cents.sum())),"Estimated purchase cost"),
          ("Unfunded units",int(plan.unfunded_qty.sum()),"Urgent suggestions"),
          ("Budget remaining",money(budget*100-int(plan.spend_cents.sum())),"After allocation"))
    st.subheader("Purchasing plan in priority order")
    st.caption("Urgent items only. Lowest days of cover minus lead time first, then lowest cover. Zero demand ranks last. Partial funding is allowed. This is a ranking heuristic.")
    table(plan,PLAN_COLUMNS)
    st.download_button("Download purchasing plan CSV",plan[PLAN_COLUMNS].to_csv(index=False),"stockwise_plan.csv","text/csv")
    with st.expander("See quantities and reasons for all recommendations",expanded=True):
        table(base.sort_values(["days_cover","store","sku"]),RISK_COLUMNS)
elif page == "What-if Decision Simulator":
    hero(page,"Change the assumptions and see how risk, replenishment and budget allocation respond.")
    left,right = st.columns(2)
    with left:
        budget = st.number_input("Scenario budget (EGP)",min_value=0,max_value=10_000_000,value=15000,step=1000)
        demand = st.slider("Demand change (%)",-100,100,25,5)
    with right:
        lead = st.slider("Supplier lead time change (days)",-10,15,3)
        safety = st.slider("Safety stock change (units)",-20,40,5)
    st.caption(f"Base budget EGP {DEFAULT_BUDGET:,}. Scenario offsets apply to every item. Lead time has a minimum of one day and safety stock has a minimum of zero.")
    scenario = evaluate(inputs,demand_change=demand,lead_change=lead,safety_change=safety)
    current_plan = allocate(base,DEFAULT_BUDGET*100)
    scenario_plan = allocate(scenario,budget*100)
    cards(("Base urgent",risk_count(base),"Store × product pairs"),
          ("Scenario urgent",risk_count(scenario),f"{risk_count(scenario)-risk_count(base):+d} vs base"),
          ("Scenario funded units",int(scenario_plan.funded_qty.sum()),f"{int(scenario_plan.funded_qty.sum()-current_plan.funded_qty.sum()):+d} vs base"),
          ("Scenario spend",money(int(scenario_plan.spend_cents.sum())),f"EGP {budget:,} ceiling"))
    compare = pd.DataFrame([
        {"Case":name,"Urgent items":risk_count(result),"Suggested units · all":int(result.suggested_qty.sum()),
         "Funded units":int(plan.funded_qty.sum()),"Unfunded urgent units":int(plan.unfunded_qty.sum()),
         "Spend (EGP)":float(plan.spend_cents.sum()/100),"Budget (EGP)":limit}
        for name,result,plan,limit in (("Base",base,current_plan,DEFAULT_BUDGET),("Scenario",scenario,scenario_plan,budget))
    ])
    st.dataframe(compare,hide_index=True,width="stretch")
    counts = pd.concat([frame.groupby("status").size().reindex(STATUSES,fill_value=0).rename(name)
                        for name,frame in (("Base",base),("Scenario",scenario))],axis=1)
    chart(px.bar(counts.reset_index().melt(id_vars="status",var_name="Case",value_name="Items"),
                 x="status",y="Items",color="Case",barmode="group",color_discrete_sequence=[PURPLE,MINT],
                 labels={"status":"Recommendation"}))
    st.subheader("Scenario purchasing plan")
    table(scenario_plan,PLAN_COLUMNS)
    with st.expander("Review item-level changes and reasons"):
        columns = ["store","sku","product","status","suggested_qty"]
        diff = base[columns].merge(scenario[columns+["explanation"]],on=columns[:3],suffixes=(" · Base"," · Scenario"))
        st.dataframe(diff.rename(columns=LABELS),hide_index=True,width="stretch")
else:
    hero(page,"Inspect both SQLite databases, update operational stock and refresh the analytical snapshot.")
    t1,t2,t3 = st.tabs(["Operational database","Data warehouse","Update inventory & ETL"])
    with t1:
        name = st.selectbox("Operational table",OP_TABLES)
        count = read(op,f'SELECT COUNT(*) AS n FROM "{name}"').iloc[0,0]
        st.caption(f"{count:,} rows · first 200 displayed")
        st.dataframe(read(op,f'SELECT * FROM "{name}" ORDER BY 1,2 LIMIT 200'),hide_index=True,width="stretch")
        st.image(str(ROOT/"docs/operational_erd.png"),caption="Operational relationships",width="stretch")
    with t2:
        name = st.selectbox("Warehouse table",DW_TABLES)
        count = read(wh,f'SELECT COUNT(*) AS n FROM "{name}"').iloc[0,0]
        run = read(wh,"SELECT loaded_at,as_of FROM ETLRun").iloc[0]
        st.caption(f"{count:,} rows · first 200 displayed · last ETL {run.loaded_at} · snapshot {run.as_of}")
        st.dataframe(read(wh,f'SELECT * FROM "{name}" ORDER BY 1 LIMIT 200'),hide_index=True,width="stretch")
        st.image(str(ROOT/"docs/warehouse_star.png"),caption="Conformed warehouse dimensions",width="stretch")
    with t3:
        st.caption("Edits change operational inventory immediately. Run ETL to update the dated warehouse snapshot. Demo edits are shared within this app instance.")
        left,right = st.columns(2)
        with left:
            store = st.selectbox("Inventory store",list(inputs.store.unique()))
        with right:
            item = st.selectbox("Inventory product",list(inputs["product"].unique()))
        selected = inputs.loc[(inputs.store == store) & (inputs["product"] == item)].iloc[0]
        with st.form("inventory_form"):
            units = st.number_input("On-hand units",min_value=0,value=int(selected.on_hand),step=1,
                                    key=f"stock_{selected.store_id}_{selected.product_id}")
            if st.form_submit_button("Save inventory"):
                update_inventory(op,int(selected.store_id),int(selected.product_id),units)
                st.session_state.notice = f"Saved {units:,} units for {item} at {store}."
                st.rerun()
        if st.button("Run ETL now",type="primary"):
            try:
                lines = load(op,wh)
                st.session_state.notice = f"ETL completed. Reconciled {lines:,} sales lines and refreshed both snapshots."
                st.rerun()
            except ValueError as error:
                st.error(str(error))
        if "notice" in st.session_state:
            st.success(st.session_state.pop("notice"))
