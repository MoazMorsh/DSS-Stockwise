"""Build the academic deck from a fresh deterministic demo dataset."""
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

from stockwise.db import AS_OF, ROOT, read, seed
from stockwise.decision import DEFAULT_BUDGET, DEMAND_SQL, allocate, evaluate

NAVY, PURPLE, MINT, AMBER, CORAL, BG = "101B3B","6558F5","16BBA5","FFB547","FF6678","F6F8FC"
MUTED, WHITE = "4D5A75","FFFFFF"


def color(value):
    return RGBColor.from_string(value)


def box(slide, x,y,w,h, fill, rounded=False):
    kind = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(kind,*map(Inches,(x,y,w,h)))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color(fill)
    shape.line.fill.background()
    if rounded:
        shape.adjustments[0] = 0.1
    return shape


def text(slide,value,x,y,w,h,size=18,tone=NAVY,bold=False):
    shape=slide.shapes.add_textbox(*map(Inches,(x,y,w,h)))
    frame=shape.text_frame
    frame.word_wrap=True
    frame.margin_left=frame.margin_right=frame.margin_top=frame.margin_bottom=0
    for index,line in enumerate(str(value).splitlines()):
        para=frame.paragraphs[0] if index==0 else frame.add_paragraph()
        para.text=line
        para.font.name="Aptos"
        para.font.size=Pt(size)
        para.font.bold=bold
        para.font.color.rgb=color(tone)
    return shape


def slide(prs, title, kicker, notes):
    s=prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb=color(BG)
    box(s,0,0,13.333,.10,PURPLE)
    text(s,kicker.upper(),.72,.42,11,.25,11,PURPLE,True)
    text(s,title,.72,.84,12,1.05,36,bold=True)
    box(s,.72,6.94,11.89,.018,"DBE1F2")
    text(s,"STOCKWISE  /  ADVANCED DECISION SUPPORT SYSTEMS",.72,7.06,11,.22,10,MUTED,True)
    text(s,f"{len(prs.slides):02d}",12.13,7.04,.5,.24,11,PURPLE,True)
    s.notes_slide.notes_text_frame.text=notes
    return s


def card(s,x,y,w,h,heading,body,accent=PURPLE):
    box(s,x,y,w,h,WHITE,True)
    box(s,x+.22,y+.26,.10,.38,accent)
    text(s,heading,x+.48,y+.23,w-.73,.58,20,bold=True)
    text(s,body,x+.25,y+.95,w-.5,h-1.05,16,MUTED)


def image(s,name,x,y,w,h):
    path=ROOT/"docs"/name
    with Image.open(path) as im:
        ratio=im.width/im.height
    width=min(w,h*ratio)
    height=width/ratio
    s.shapes.add_picture(str(path), Inches(x+(w-width)/2), Inches(y+(h-height)/2),
                         width=Inches(width),height=Inches(height))


def build(destination):
    with TemporaryDirectory() as directory:
        op=Path(directory)/"demo.sqlite"
        seed(op)
        data=read(op,DEMAND_SQL,(AS_OF.isoformat(),AS_OF.isoformat()))
    base=evaluate(data)
    scenario=evaluate(data,demand_change=25,lead_change=3,safety_change=5)
    base_plan=allocate(base,DEFAULT_BUDGET*100)
    scenario_plan=allocate(scenario,15000*100)
    rice=base.loc[(base.store_id==1)&(base.product_id==1)].iloc[0]
    prs=Presentation()
    prs.slide_width=Inches(13.333)
    prs.slide_height=Inches(7.5)
    s=prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb=color(NAVY)
    box(s,9,0,4.333,7.5,"27226B")
    for i, (w,h,c) in enumerate([(2.04,1.30,PURPLE),(2.04,1.30,MINT),(2.04,1.30,AMBER)]):
        box(s,10.15+(i%2)*.42,2.0+i*1.46,w,h,c,True)
        box(s,10.43+(i%2)*.42,2.32+i*1.46,.86,.085,NAVY)
        box(s,10.43+(i%2)*.42,2.56+i*1.46,.58,.085,NAVY)
    text(s,"MASTER’S PROJECT  /  ADVANCED DECISION SUPPORT SYSTEMS",.86,.77,8,.55,13,"9AF0DF",True)
    text(s,"StockWise",.86,2.15,8,1.3,72,WHITE,True)
    text(s,"Retail Inventory & Replenishment\nDecision Support System",.92,3.61,7.65,1.4,28,WHITE)
    text(s,"Fictional retail network  •  30 November 2026 demo cutoff",.92,6.48,8,.40,14,"BCC4EF")
    s.notes_slide.notes_text_frame.text="Introduce StockWise as a standalone academic prototype. It demonstrates how a manager moves from sales history and physical stock to a purchasing recommendation."

    s=slide(prs,"The retail inventory decision","Business problem",
            "Store managers need to decide when to reorder. Procurement has a shared budget. Lead times create urgency even before stock reaches zero. Historical sales are observable, while actual lost demand is not.")
    card(s,.72,2.10,3.78,3.25,"Stockouts","A product can run out before its supplier can deliver.",CORAL)
    card(s,4.77,2.10,3.78,3.25,"Excess stock","Over-ordering ties up working capital across stores.",AMBER)
    card(s,8.82,2.10,3.78,3.25,"Shared budget","Procurement needs a repeatable way to fund urgent lines first.",MINT)
    text(s,"Demo scope   3 stores   /   24 products   /   112 days of fictional sales",.75,6.04,11.8,.50,20,PURPLE,True)

    s=slide(prs,"Objectives and target users","Decision ownership",
            "The store manager maintains the reported count. Procurement uses the prioritized plan to decide quantities. Executives track risks and compare decisions under changing assumptions.")
    for i,(title,body) in enumerate([
        ("Store manager","Inspect SKU-level stock and update current physical counts."),
        ("Inventory planner","Detect reorder risk and explain recommended quantities."),
        ("Purchasing manager","Fund urgent items within a shared budget and test disruptions."),
    ]):
        card(s,.72+i*4.05,2.15,3.78,3.72,title,body,[PURPLE,MINT,CORAL][i])

    s=slide(prs,"Data-driven and model-driven DSS","DSS classification",
            "This is a hybrid DSS. The warehouse supports the intelligence step. The decision formulas and scenarios support design. The user reviews the plan and makes the final choice. Budget allocation is a deterministic heuristic.")
    card(s,.72,2.0,5.78,2.8,"Data-driven component","Summarize sales and compare stores, categories and time periods.",PURPLE)
    card(s,6.82,2.0,5.78,2.8,"Model-driven component","Apply a reorder policy, rank urgent purchases and evaluate what-if inputs.",MINT)
    text(s,"Semi-structured decision",.74,5.2,11,.48,23,bold=True)
    text(s,"The rules produce a reproducible plan. Managers review it before placing orders.",.74,5.83,11.7,.65,18,MUTED)

    s=slide(prs,"System architecture","Application and data flow",
            "The app uses two separate SQLite files. Current inventory and recent sales drive live recommendations. ETL writes the sales and base decision facts. What-if experiments stay in memory.")
    for i,(title,body) in enumerate([
        ("Operational SQLite","Sales receipts, store inventory and procurement documents."),
        ("Python ETL","Extract, validate, calculate and load dimensional facts."),
        ("Warehouse SQLite","Conformed dimensions and three analytical fact tables."),
    ]):
        card(s,.72+i*4.05,2.10,3.78,2.8,title,body,[PURPLE,MINT,AMBER][i])
        if i<2:
            text(s,"→",4.48+i*4.05,3.2,.35,.50,18,PURPLE,True)
    box(s,.72,5.28,11.88,.96,NAVY,True)
    text(s,"Streamlit + Plotly   /   Warehouse analytics, live decisions and session scenarios",.97,5.55,11.4,.52,19,WHITE,True)

    s=slide(prs,"Operational database and ERD","Transactional data",
            "SaleItems and PurchaseOrderItems split headers from product line items. Inventory has one row per store and product. A foreign-key constraint prevents orphan references and a check rejects negative stock.")
    image(s,"operational_erd.png",.72,1.89,11.88,4.45)
    text(s,"Nine normalized tables  •  Composite keys for inventory and line items",.74,6.48,11.8,.36,14,MUTED)

    s=slide(prs,"Warehouse and star schema","Analytical data",
            "FactSales grain is one receipt times one product. Both snapshot facts use date times store times product. DimProduct flattens category, and all four dimensions are shared across the facts. On-hand inventory should be summed at a single cutoff date.")
    image(s,"warehouse_star.png",.72,1.90,11.88,4.34)
    text(s,"Sales grain is receipt × product. Snapshot grain is date × store × product.",.74,6.45,11.8,.40,15,MUTED)

    s=slide(prs,"ETL workflow","Warehouse refresh",
            "The source queries run in a read transaction. The code validates foreign keys and inventory coverage. After warehouse writes it reconciles the number of sales lines and total revenue. The same snapshot date is replaced on each run.")
    for i,(title,body) in enumerate([
        ("Extract","Read a consistent operational snapshot through the cutoff date."),
        ("Transform","Resolve dimension keys, calculate line revenue and evaluate reorder rules."),
        ("Validate & load","Check relationships and coverage. Reconcile sales before committing."),
    ]):
        card(s,.72+i*4.05,2.08,3.78,3.44,title,body,[PURPLE,MINT,AMBER][i])
    text(s,"Repeated ETL runs preserve the same fact grains and keys.",.74,6.03,11.5,.5,19,PURPLE,True)

    s=slide(prs,"Decision model and formulas","Replenishment rules",
            "At or below the reorder point means Reorder Now. Between the point and the target means Monitor. At or above target means Healthy Stock unless it also equals the reorder point. Cover is undefined at zero demand. The quantity is rounded up to whole units.")
    formulas=[
        ("Daily demand","Trailing 30-day units sold ÷ 30"),
        ("Days of cover","Current on hand ÷ daily demand"),
        ("Reorder point","Daily demand × lead days + safety units"),
        ("Target level","Daily demand × (lead days + 14) + safety units"),
        ("Suggested order","Round up max(0, target level − current on hand)"),
    ]
    for i,(label,formula) in enumerate(formulas):
        y=2+i*.65
        box(s,.72,y,11.86,.53,WHITE,True)
        text(s,label,.91,y+.10,3.2,.33,16,bold=True)
        text(s,formula,4,y+.10,8.3,.33,16,MUTED)
    text(s,"Budget priority   Lowest stock cover minus lead time first. Fund whole units within the remaining budget.",.73,5.74,11.8,.75,17,PURPLE,True)

    s=slide(prs,"Website demonstration","Live walkthrough",
            "Start on Executive Dashboard, then open Inventory Health and locate Basmati Rice in Maadi. Open Reorder Recommendations and explain the computed row. Adjust budget in the simulator. Finally edit a count and run ETL to show the database boundary.")
    card(s,.72,2.04,4.12,3.96,"Basmati Rice · Maadi",
         f"{int(rice.on_hand)} units on hand\n{rice.daily_demand:.2f} units/day over trailing 30 days\n{rice.reorder_point:.2f}-unit reorder point\n{int(rice.suggested_qty)} suggested units",CORAL)
    image(s,"dashboard_demo.png",5.04,1.80,7.55,4.72)
    text(s,"Dashboard → Inventory Health → Recommendations → Simulator → Database Explorer",
         .75,6.52,11.8,.31,14,MUTED)

    s=slide(prs,"Constrained budget under higher demand","Scenario results",
            "These are computed results from the app's default scenario. Demand, lead time and safety stock all increase while the budget falls. Ask which constraint the manager would relax. Funded units reflect the priority order and product costs.")
    text(s,"Scenario assumptions    +25% demand  /  +3 lead days  /  +5 safety units",.73,1.83,11.8,.5,17,MUTED)
    box(s,.72,2.50,11.88,.52,NAVY,True)
    for value,x in [("Measure",.96),("Base case",7.1),("Scenario",9.8)]:
        text(s,value,x,2.60,2.6,.35,16,WHITE,True)
    metrics=[
        ("Purchasing budget",f"EGP {DEFAULT_BUDGET:,}","EGP 15,000"),
        ("Urgent store × SKU pairs",base.status.eq("Reorder Now").sum(),scenario.status.eq("Reorder Now").sum()),
        ("Funded units",base_plan.funded_qty.sum(),scenario_plan.funded_qty.sum()),
        ("Unfunded urgent units",base_plan.unfunded_qty.sum(),scenario_plan.unfunded_qty.sum()),
        ("Planned spend",f"EGP {base_plan.spend_cents.sum()/100:,.2f}",f"EGP {scenario_plan.spend_cents.sum()/100:,.2f}"),
    ]
    for i,(name,b,v) in enumerate(metrics):
        y=3.08+i*.57
        box(s,.72,y,11.88,.51,WHITE,True)
        for value,x,w in [(name,.96,6),(b,7.10,2.6),(v,9.8,2.6)]:
            text(s,value,x,y+.10,w,.34,15,bold=x==9.8)
    text(s,"Source   StockWise decision engine, synthetic demo data at 30 November 2026",.74,6.44,11.8,.35,12,MUTED)

    s=slide(prs,"Conclusion and limitations","Assessment",
            "Present this as an academic feasibility demonstration. A production system would need historical stock counts, true demand estimation, incoming orders and stronger purchasing constraints. The greedy priority sequence has no optimality guarantee.")
    card(s,.72,2.05,5.7,3.65,"What the system delivers",
         "A traceable reorder recommendation per store and SKU, a budget-compliant plan and reproducible what-if comparisons.",MINT)
    card(s,6.86,2.05,5.72,3.65,"Limits of the model",
         "Synthetic data, constant average demand, no in-transit stock or supplier minimums, and a priority heuristic without an optimality guarantee.",AMBER)
    text(s,"The manager owns the final purchase decision.",.74,6.17,11.8,.45,22,PURPLE,True)
    prs.save(destination)


if __name__ == "__main__":
    build(ROOT/"StockWise_Academic_Presentation.pptx")
