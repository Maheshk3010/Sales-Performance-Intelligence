"""Build output/Sales_Delivery_Performance.xlsx

Formula-driven sheets (over the Orders data sheet):
  Monthly_Sales     orders, revenue, AOV, late rate per month (COUNTIFS / SUMIFS / AVERAGEIFS)
  Delivery_by_State late rate and reviews per customer state
  Review_vs_Late    low-review share for late vs on-time orders within each delivery-time band
  Checks            Excel results compared with the Python results
Value sheets: Seller_Scorecard, Categories, Payments, Data_Quality, Payment_Recon
"""

from __future__ import annotations

import json

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from config import MODEL_DIR, OUT

FONT = "Arial"
BODY, BOLD = Font(name=FONT), Font(name=FONT, bold=True)
HEAD_FONT = Font(name=FONT, bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="1F3A5F")
NOTE = Font(name=FONT, italic=True, color="555555")
LINK = Font(name=FONT, color="008000")
RED = PatternFill("solid", fgColor="FBE0DE")
PCT, BRL, INT, DEC = "0.0%", "R$ #,##0", "#,##0", "0.00"
BANDS = [("0-7", 0, 7), ("8-14", 7, 14), ("15-21", 14, 21), ("22-30", 21, 30), ("31+", 30, 100000)]


def head(ws, row, labels, widths=None):
    for i, label in enumerate(labels, start=1):
        c = ws.cell(row=row, column=i, value=label)
        c.font, c.fill = HEAD_FONT, HEAD_FILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    if widths:
        for i, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = w


def values(ws, df, row=1, formats=None, widths=None):
    head(ws, row, list(df.columns), widths)
    for r, rec in enumerate(df.itertuples(index=False), start=row + 1):
        for c, v in enumerate(rec, start=1):
            ws.cell(row=r, column=c, value=None if (isinstance(v, float) and pd.isna(v)) else v).font = BODY
    for col, fmt in (formats or {}).items():
        ci = list(df.columns).index(col) + 1
        for r in range(row + 1, row + 1 + len(df)):
            ws.cell(row=r, column=ci).number_format = fmt
    ws.freeze_panes = ws.cell(row=row + 1, column=1)


def chart_basics(ch, title):
    ch.title = title
    ch.roundedCorners = False
    ch.title.overlay = False
    if ch.legend is not None:
        ch.legend.overlay = False
    ch.x_axis.delete = ch.y_axis.delete = False


def main() -> None:
    kpi = json.loads((OUT / "kpi_summary.json").read_text())
    fo = pd.read_csv(MODEL_DIR / "fact_orders.csv")
    cust = pd.read_csv(MODEL_DIR / "dim_customer.csv", usecols=["customer_id", "state"])
    fo = fo[fo["in_window"]].merge(cust, on="customer_id")
    fo["fulfilled"] = (fo["is_fulfilled"] & fo["items"].notna()).astype(int)
    fo["revenue"] = fo["items_value"].where(fo["fulfilled"] == 1, 0).round(2)
    fo["delivered"] = fo["delivery_measured"].astype(int)
    fo["late"] = fo["is_late"].where(fo["delivered"] == 1)
    assert set(fo["late"].dropna().unique()) <= {0.0, 1.0}, "is_late must be numeric 1/0"
    fo["low_review"] = (fo["review_score"] <= 2).astype(int).where(fo["review_score"].notna())
    fo["review_before_delivery"] = fo["review_before_delivery"].where(fo["delivered"] == 1)
    data = fo[["order_id", "month", "state", "order_status", "fulfilled", "revenue", "delivered", "delivery_days",
               "late", "review_score", "low_review", "review_before_delivery"]].sort_values(["month", "order_id"])
    wb = Workbook()

    # ---------------------------------------------------------------- Orders (data)
    od = wb.active
    od.title = "Orders"
    values(od, data, formats={"revenue": "#,##0.00", "delivery_days": DEC}, widths=[34, 9, 7, 12, 9, 11, 9, 12, 6, 12, 11, 21])
    n = len(data) + 1
    col = {c: get_column_letter(i + 1) for i, c in enumerate(data.columns)}
    R = {c: f"Orders!${col[c]}$2:${col[c]}${n}" for c in data.columns}

    # ---------------------------------------------------------------- Monthly_Sales (formulas)
    ms = wb.create_sheet("Monthly_Sales", 0)
    labels = ["Month", "Orders (fulfilled)", "Revenue (R$)", "AOV (R$)", "Cancelled / unavailable", "Delivered", "Late rate", "Avg review"]
    head(ms, 1, labels, [10, 16, 15, 11, 20, 11, 10, 11])
    months = sorted(data["month"].unique())
    for r, m in enumerate(months, start=2):
        ms.cell(row=r, column=1, value=m).font = BODY
        ms.cell(row=r, column=2, value=f'=COUNTIFS({R["month"]},A{r},{R["fulfilled"]},1)').number_format = INT
        ms.cell(row=r, column=3, value=f'=SUMIFS({R["revenue"]},{R["month"]},A{r})').number_format = BRL
        ms.cell(row=r, column=4, value=f"=IFERROR(C{r}/B{r},0)").number_format = "R$ #,##0.00"
        ms.cell(row=r, column=5, value=f'=IFERROR(1-B{r}/COUNTIFS({R["month"]},A{r}),0)').number_format = PCT
        ms.cell(row=r, column=6, value=f'=COUNTIFS({R["month"]},A{r},{R["delivered"]},1)').number_format = INT
        ms.cell(row=r, column=7, value=f'=IFERROR(SUMIFS({R["late"]},{R["month"]},A{r})/F{r},0)').number_format = PCT
        ms.cell(row=r, column=8, value=f'=IFERROR(AVERAGEIFS({R["review_score"]},{R["month"]},A{r}),0)').number_format = DEC
    t = len(months) + 2
    ms.cell(row=t, column=1, value="Total").font = BOLD
    for c, f, fmt in [(2, f"=SUM(B2:B{t - 1})", INT), (3, f"=SUM(C2:C{t - 1})", BRL), (4, f"=C{t}/B{t}", "R$ #,##0.00"),
                      (6, f"=SUM(F2:F{t - 1})", INT), (7, f'=SUM({R["late"]})/F{t}', PCT)]:
        cell = ms.cell(row=t, column=c, value=f)
        cell.number_format, cell.font = fmt, BOLD
    ms.conditional_formatting.add(f"G2:G{t - 1}", ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="F4A6A0"))
    lc = LineChart()
    chart_basics(lc, "Fulfilled orders per month")
    lc.add_data(Reference(ms, min_col=2, min_row=1, max_row=t - 1), titles_from_data=True)
    lc.set_categories(Reference(ms, min_col=1, min_row=2, max_row=t - 1))
    lc.legend = None
    lc.height, lc.width = 8, 18
    ms.add_chart(lc, "J2")
    ms.freeze_panes = "B2"

    # ---------------------------------------------------------------- Delivery_by_State (formulas)
    ds = wb.create_sheet("Delivery_by_State", 1)
    head(ds, 1, ["State", "Delivered", "Late", "Late rate", "Avg review", "Low-review share"], [8, 11, 9, 10, 11, 15])
    states = data[data["delivered"] == 1]["state"].value_counts().index.tolist()
    for r, s in enumerate(states, start=2):
        ds.cell(row=r, column=1, value=s).font = BODY
        ds.cell(row=r, column=2, value=f'=COUNTIFS({R["state"]},A{r},{R["delivered"]},1)').number_format = INT
        ds.cell(row=r, column=3, value=f'=SUMIFS({R["late"]},{R["state"]},A{r})').number_format = INT
        ds.cell(row=r, column=4, value=f"=IFERROR(C{r}/B{r},0)").number_format = PCT
        ds.cell(row=r, column=5, value=f'=IFERROR(AVERAGEIFS({R["review_score"]},{R["state"]},A{r},{R["delivered"]},1),0)').number_format = DEC
        ds.cell(row=r, column=6, value=f'=IFERROR(AVERAGEIFS({R["low_review"]},{R["state"]},A{r},{R["delivered"]},1),0)').number_format = PCT
    ds.conditional_formatting.add(f"D2:D{len(states) + 1}", ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="F4A6A0"))
    ds.cell(row=len(states) + 3, column=1, value="Sorted by delivered orders. Late = delivered after the estimated delivery date.").font = NOTE
    ds.freeze_panes = "B2"

    # ---------------------------------------------------------------- Review_vs_Late (formulas)
    rl = wb.create_sheet("Review_vs_Late", 2)
    rl["A1"] = "Share of 1–2 star reviews: late vs on-time orders that took the same number of days to arrive"
    rl["A1"].font = BOLD
    hdr = ["Delivery days", "From (>)", "To (≤)", "On-time orders", "On-time low-review share", "Late orders", "Late low-review share", "Gap (pts)"]
    tables = [
        (3, "A. Reviews written AFTER the order arrived (main comparison)", ',' + R["review_before_delivery"] + ',0'),
        (12, "B. All reviews (includes reviews written while the customer was still waiting)", ""),
    ]
    for top, title, extra in tables:
        rl.cell(row=top, column=1, value=title).font = BOLD
        head(rl, top + 1, hdr, [13, 9, 8, 14, 22, 11, 20, 10])
        for r, (label, lo, hi) in enumerate(BANDS, start=top + 2):
            rl.cell(row=r, column=1, value=label).font = BODY
            rl.cell(row=r, column=2, value=lo).font = BODY
            rl.cell(row=r, column=3, value=hi).font = BODY
            base = f'{R["delivery_days"]},">"&B{r},{R["delivery_days"]},"<="&C{r},{R["review_score"]},">0"{extra}'
            rl.cell(row=r, column=4, value=f'=COUNTIFS({base},{R["late"]},0)').number_format = INT
            rl.cell(row=r, column=5, value=f'=IFERROR(COUNTIFS({base},{R["late"]},0,{R["low_review"]},1)/D{r},0)').number_format = PCT
            rl.cell(row=r, column=6, value=f'=COUNTIFS({base},{R["late"]},1)').number_format = INT
            rl.cell(row=r, column=7, value=f'=IFERROR(COUNTIFS({base},{R["late"]},1,{R["low_review"]},1)/F{r},0)').number_format = PCT
            rl.cell(row=r, column=8, value=f"=(G{r}-E{r})*100").number_format = "0.0"
    rl.cell(row=20, column=1, value=(f"{kpi['late_reviews_before_delivery_share']:.1%} of late orders' reviews were written before the order arrived "
                                      f"(on-time orders: {kpi['on_time_reviews_before_delivery_share']:.2%}), so table B mixes in "
                                      "'my order has not come' complaints. Table A is the fair comparison.")).font = NOTE
    rl.cell(row=21, column=1, value="z-test per band: output/review_vs_late_by_days_after_delivery.csv. The 0–7 day band has too few late orders for a conclusion.").font = NOTE
    bc = BarChart()
    chart_basics(bc, "After-delivery reviews: low-review share, same delivery time")
    bc.add_data(Reference(rl, min_col=5, min_row=4, max_row=9), titles_from_data=True)
    bc.add_data(Reference(rl, min_col=7, min_row=4, max_row=9), titles_from_data=True)
    bc.set_categories(Reference(rl, min_col=1, min_row=5, max_row=9))
    bc.y_axis.number_format = "0%"
    bc.height, bc.width = 8, 16
    rl.add_chart(bc, "J3")

    # ---------------------------------------------------------------- Seller_Scorecard / Categories / Payments (values)
    sc = wb.create_sheet("Seller_Scorecard")
    sl = pd.read_csv(OUT / "seller_scorecard.csv")
    sl = sl[["rank", "seller_id", "revenue", "revenue_share", "cum_revenue_share", "orders", "delivered", "late_rate", "avg_review"]]
    values(sc, sl, formats={"revenue": BRL, "revenue_share": "0.00%", "cum_revenue_share": PCT, "late_rate": PCT, "avg_review": DEC},
           widths=[6, 34, 13, 13, 17, 8, 10, 10, 11])
    sc.conditional_formatting.add(f"H2:H{len(sl) + 1}", CellIsRule(operator="greaterThan", formula=["0.15"], fill=RED))
    sc.auto_filter.ref = f"A1:I{len(sl) + 1}"
    ct = wb.create_sheet("Categories")
    cat = pd.read_csv(OUT / "category_performance.csv")
    values(ct, cat, formats={"revenue": BRL, "avg_price": "R$ #,##0.00", "late_rate": PCT, "avg_review": DEC, "revenue_share": PCT},
           widths=[36, 13, 8, 8, 11, 10, 11, 13])
    pm = wb.create_sheet("Payments")
    values(pm, pd.read_csv(OUT / "payment_mix.csv"), formats={"share": PCT, "avg_payment": "R$ #,##0.00"}, widths=[18, 9, 20, 13, 8])

    dq = wb.create_sheet("Data_Quality")
    values(dq, pd.read_csv(OUT / "data_quality_log.csv"), widths=[10, 50, 14, 50])
    pr = wb.create_sheet("Payment_Recon")
    rec = pd.read_csv(OUT / "payment_reconciliation.csv")
    summ = rec.groupby(["status", "order_status"]).agg(orders=("order_id", "size"), payment_value=("payment_value", "sum")).round(2).reset_index()
    values(pr, summ, formats={"payment_value": "R$ #,##0.00"}, widths=[22, 14, 9, 15])
    pr.cell(row=len(summ) + 3, column=1, value="Detail of every unmatched order: output/payment_reconciliation.csv").font = NOTE

    # ---------------------------------------------------------------- Checks
    ck = wb.create_sheet("Checks", 3)
    head(ck, 1, ["Check", "Excel", "Python", "Difference"], [44, 16, 16, 12])
    st = pd.read_csv(OUT / "delivery_by_state.csv").set_index("state")
    rv = pd.read_csv(OUT / "review_vs_late_by_days.csv").set_index("delivery_days")
    checks = [
        ("Fulfilled orders", f"=Monthly_Sales!B{t}", kpi["fulfilled_orders"], 0),
        ("Revenue (R$)", f"=Monthly_Sales!C{t}", kpi["revenue_brl"], 2),
        ("Delivered orders", f"=Monthly_Sales!F{t}", kpi["delivered_orders"], 0),
        ("Late rate", f"=Monthly_Sales!G{t}", kpi["late_rate"], 4),
        ("RJ late rate", '=INDEX(Delivery_by_State!D:D,MATCH("RJ",Delivery_by_State!A:A,0))', float(st.loc["RJ", "late_rate"]), 4),
        ("8–14 days, after-delivery reviews: late low-review share", "=Review_vs_Late!G6", kpi["after_b8_14"][1], 4),
        ("8–14 days, all reviews: late low-review share", "=Review_vs_Late!G15", float(rv.loc["8-14", "late_low_share"]), 4),
    ]
    for i, (label, f, py, dp) in enumerate(checks, start=2):
        ck.cell(row=i, column=1, value=label).font = BODY
        ck.cell(row=i, column=2, value=f).number_format = "#,##0.0000"
        ck.cell(row=i, column=3, value=py).number_format = "#,##0.0000"
        ck.cell(row=i, column=4, value=f"=ROUND(B{i}-C{i},{dp})")
    e = len(checks) + 3
    ck.cell(row=e, column=1, value="All checks pass").font = BOLD
    ck.cell(row=e, column=2, value=f'=IF(SUMPRODUCT(ABS(D2:D{e - 2}))=0,"YES","NO")').font = BOLD

    # ---------------------------------------------------------------- Summary
    s = wb.create_sheet("Summary", 0)
    s.column_dimensions["A"].width = 48
    s.column_dimensions["B"].width = 16
    s["A1"] = "Sales & Delivery Performance — Olist marketplace, Brazil (Jan 2017 – Aug 2018)"
    s["A1"].font = Font(name=FONT, bold=True, size=14)
    s["A2"] = "Source: Brazilian E-Commerce Public Dataset by Olist (Kaggle), CC BY-NC-SA 4.0. Amounts in Brazilian reais (R$)."
    s["A2"].font = NOTE
    s["A4"] = "Headline KPIs"
    s["A4"].font = BOLD
    tiles = [
        ("Fulfilled orders", f"=Monthly_Sales!B{t}", INT),
        ("Revenue (item value, R$)", f"=Monthly_Sales!C{t}", BRL),
        ("Average order value (R$)", f"=Monthly_Sales!D{t}", "R$ #,##0.00"),
        ("Late delivery rate", f"=Monthly_Sales!G{t}", PCT),
        ("Median delivery time (days)", kpi["median_delivery_days"], "0.0"),
        ("Median promised time (days)", kpi["median_promised_days"], "0"),
        ("Avg review: on-time orders", kpi["on_time_avg_review"], DEC),
        ("Avg review: late orders (all reviews)", kpi["late_avg_review"], DEC),
        ("Avg review: late orders (written after delivery)", kpi["after_late_avg_review"], DEC),
        ("Late orders reviewed before they arrived", kpi["late_reviews_before_delivery_share"], PCT),
        ("Revenue from top 10% of sellers", kpi["top10pct_revenue_share"], PCT),
        ("Customers who ordered more than once", kpi["repeat_customer_share"], PCT),
    ]
    for i, (label, v, fmt) in enumerate(tiles, start=5):
        s.cell(row=i, column=1, value=label).font = BODY
        c = s.cell(row=i, column=2, value=v)
        c.number_format, c.font = fmt, (LINK if isinstance(v, str) else BOLD)
    f0 = 5 + len(tiles) + 1
    s.cell(row=f0, column=1, value="Key findings (numbers computed in src/analysis.py)").font = BOLD
    pal = kpi["promise_actual_late"]
    lines = [
        f"Revenue grew from R${kpi['revenue_jan_aug_2017'] / 1e6:.2f}M (Jan–Aug 2017) to R${kpi['revenue_jan_aug_2018'] / 1e6:.2f}M (Jan–Aug 2018).",
        f"{kpi['late_reviews_before_delivery_share']:.0%} of late orders were reviewed before they arrived; most of the bad reviews come from waiting.",
        f"Counting only reviews written after delivery, late orders still get more 1–2 star reviews: {kpi['after_b15_21'][1]:.1%} vs {kpi['after_b15_21'][0]:.1%} for orders that took 15–21 days.",
        f"The late rate follows the promise: Mar 2018 promised {pal['2018-03'][0]:.0f} days, took {pal['2018-03'][1]} and was {pal['2018-03'][2]:.1%} late; Jun 2018 promised {pal['2018-06'][0]:.0f}, took {pal['2018-06'][1]} and was {pal['2018-06'][2]:.1%} late.",
        f"From São Paulo sellers, {kpi['route_sp_rj'][1]:.1%} of orders to Rio arrive late vs {kpi['route_sp_mg'][1]:.1%} to Minas Gerais, with a similar promise.",
        f"{kpi['paid_no_items_orders']} orders were paid (R${kpi['paid_no_items_value']:,.0f}) but never had items: check refunds.",
    ]
    for i, line in enumerate(lines, start=f0 + 1):
        s.cell(row=i, column=1, value=line).font = BODY
    s.cell(row=f0 + len(lines) + 2, column=1, value="Details, method and limitations: README.md and docs/METHOD.md").font = NOTE

    wb.save(OUT / "Sales_Delivery_Performance.xlsx")
    print("saved output/Sales_Delivery_Performance.xlsx")


if __name__ == "__main__":
    main()
