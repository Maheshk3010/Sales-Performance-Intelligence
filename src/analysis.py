"""Sales, delivery, review and seller analysis on the star schema (pandas).

Definitions (details in docs/METHOD.md):
- Window: orders purchased Jan 2017 - Aug 2018.
- Fulfilled order: status not canceled / unavailable AND at least one item (5 orders have a
  fulfilled status but no items; they carry no revenue and are left out).
- Revenue: sum of item prices of fulfilled orders. Freight is reported separately.
- AOV: revenue / fulfilled orders.
- Late: delivered on a calendar day after the estimated delivery date (delivered orders with a delivery date only).
- Low review: 1 or 2 stars.

Outputs: output/*.csv and output/kpi_summary.json
"""

from __future__ import annotations

import json
import math

import pandas as pd

from config import MODEL_DIR, OUT

DAY_BUCKETS = [-1, 7, 14, 21, 30, 10_000]
DAY_LABELS = ["0-7", "8-14", "15-21", "22-30", "31+"]


def load() -> dict[str, pd.DataFrame]:
    m = {n: pd.read_csv(MODEL_DIR / f"{n}.csv") for n in
         ["fact_orders", "fact_order_items", "dim_customer", "dim_seller", "dim_product"]}
    fo = m["fact_orders"]
    fo["is_fulfilled"] = fo["is_fulfilled"] & fo["items"].notna()
    return m


def two_prop(a1, n1, a2, n2):
    p = (a1 + a2) / (n1 + n2)
    z = (a1 / n1 - a2 / n2) / math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    return z, math.erfc(abs(z) / math.sqrt(2))


def monthly_sales(fo: pd.DataFrame, fi: pd.DataFrame) -> pd.DataFrame:
    ful = fo[fo["in_window"] & fo["is_fulfilled"]]
    items = fi[fi["order_id"].isin(ful["order_id"])].merge(ful[["order_id", "month"]], on="order_id")
    out = pd.DataFrame({
        "orders": ful.groupby("month").size(),
        "customers": ful.groupby("month")["customer_unique_id"].nunique(),
        "items": items.groupby("month").size(),
        "revenue": items.groupby("month")["price"].sum().round(2),
        "freight": items.groupby("month")["freight_value"].sum().round(2),
    })
    out["aov"] = (out["revenue"] / out["orders"]).round(2)
    out["freight_share"] = (out["freight"] / (out["revenue"] + out["freight"])).round(4)
    all_orders = fo[fo["in_window"]].groupby("month").size()
    out["cancel_or_unavailable_rate"] = (1 - out["orders"] / all_orders).round(4)
    return out.reset_index()


def delivery(fo: pd.DataFrame, cust: pd.DataFrame, seller_state: pd.Series) -> dict[str, pd.DataFrame]:
    d = fo[fo["in_window"] & fo["delivery_measured"]].merge(cust[["customer_id", "state", "region"]], on="customer_id")
    d["is_late"] = d["is_late"].astype(bool)
    by_month = d.groupby("month").agg(delivered=("order_id", "size"), late_rate=("is_late", "mean"),
                                      median_days=("delivery_days", "median"), median_promised=("promised_days", "median")).round(4)
    by_state = d.groupby(["state", "region"]).agg(delivered=("order_id", "size"), late_rate=("is_late", "mean"),
                                                  median_days=("delivery_days", "median"), median_promised=("promised_days", "median"),
                                                  avg_review=("review_score", "mean")).round(4).reset_index()
    by_state = by_state.sort_values("delivered", ascending=False)
    # seller state -> customer state route for the biggest routes
    d["seller_state"] = d["order_id"].map(seller_state)
    routes = d.groupby(["seller_state", "state"]).agg(delivered=("order_id", "size"), late_rate=("is_late", "mean"),
                                                      median_days=("delivery_days", "median")).round(4).reset_index()
    routes = routes.rename(columns={"state": "customer_state"}).sort_values("delivered", ascending=False)
    return {"orders": d, "by_month": by_month.reset_index(), "by_state": by_state, "routes": routes}


def review_vs_late(d: pd.DataFrame, after_delivery_only: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Low-review share of late vs on-time orders within the same delivery-time band.
    after_delivery_only=True keeps only reviews written after the order arrived: 74% of
    late orders' reviews were written while the customer was still waiting."""
    r = d[d["review_score"].notna()].copy()
    if after_delivery_only:
        r = r[r["review_before_delivery"] == 0]
    r["low_review"] = r["review_score"] <= 2
    r["days_bucket"] = pd.cut(r["delivery_days"], DAY_BUCKETS, labels=DAY_LABELS)
    overall = r.groupby("is_late").agg(orders=("order_id", "size"), avg_review=("review_score", "mean"),
                                       low_review_share=("low_review", "mean")).round(4).reset_index()
    rows = []
    for b, g in r.groupby("days_bucket", observed=True):
        on, late = g[~g["is_late"]], g[g["is_late"]]
        if len(late) < 30:
            continue
        z, p = two_prop(late["low_review"].sum(), len(late), on["low_review"].sum(), len(on))
        rows.append({"delivery_days": b, "on_time_orders": len(on), "on_time_low_share": round(on["low_review"].mean(), 4),
                     "on_time_avg_review": round(on["review_score"].mean(), 3), "late_orders": len(late),
                     "late_low_share": round(late["low_review"].mean(), 4), "late_avg_review": round(late["review_score"].mean(), 3),
                     "z": round(z, 2), "p_value": float(f"{p:.3g}")})
    return overall, pd.DataFrame(rows)


def sellers(fo, fi, d) -> pd.DataFrame:
    ful = fo[fo["in_window"] & fo["is_fulfilled"]]["order_id"]
    items = fi[fi["order_id"].isin(ful)]
    s = items.groupby("seller_id").agg(revenue=("price", "sum"), orders=("order_id", "nunique"), items=("order_item_id", "size"))
    one_seller = items.groupby("order_id")["seller_id"].first()
    dd = d.assign(seller_id=d["order_id"].map(one_seller))
    s = s.join(dd.groupby("seller_id").agg(delivered=("order_id", "size"), late_rate=("is_late", "mean"),
                                           avg_review=("review_score", "mean")))
    s = s.sort_values("revenue", ascending=False)
    s["revenue_share"] = s["revenue"] / s["revenue"].sum()
    s["cum_revenue_share"] = s["revenue_share"].cumsum()
    s["rank"] = range(1, len(s) + 1)
    # keep full precision on shares: small sellers' shares round to 0 at 4 decimals
    return s.round({"revenue": 2, "late_rate": 4, "avg_review": 4, "revenue_share": 8, "cum_revenue_share": 8}).reset_index()


def categories(fo, fi, prod, d) -> pd.DataFrame:
    ful = fo[fo["in_window"] & fo["is_fulfilled"]]["order_id"]
    items = fi[fi["order_id"].isin(ful)].merge(prod[["product_id", "category"]], on="product_id")
    c = items.groupby("category").agg(revenue=("price", "sum"), items=("order_item_id", "size"), orders=("order_id", "nunique"),
                                      avg_price=("price", "mean"))
    main_cat = items.sort_values("price", ascending=False).drop_duplicates("order_id").set_index("order_id")["category"]
    dd = d.assign(category=d["order_id"].map(main_cat))
    c = c.join(dd.groupby("category").agg(late_rate=("is_late", "mean"), avg_review=("review_score", "mean")))
    c["revenue_share"] = c["revenue"] / c["revenue"].sum()
    return c.sort_values("revenue", ascending=False).round(4).reset_index()


def payments(fo) -> pd.DataFrame:
    f = fo[fo["in_window"] & fo["is_fulfilled"] & fo["main_payment_type"].notna()]
    p = f.groupby("main_payment_type").agg(orders=("order_id", "size"), median_installments=("installments", "median"),
                                           avg_payment=("payment_value", "mean"))
    p["share"] = p["orders"] / p["orders"].sum()
    return p.round(4).sort_values("orders", ascending=False).reset_index()


def main() -> dict:
    m = load()
    fo, fi, cust, sel, prod = m["fact_orders"], m["fact_order_items"], m["dim_customer"], m["dim_seller"], m["dim_product"]
    ms = monthly_sales(fo, fi)
    seller_state = fi.drop_duplicates("order_id").set_index("order_id")["seller_id"].map(sel.set_index("seller_id")["state"])
    dl = delivery(fo, cust, seller_state)
    overall, strat = review_vs_late(dl["orders"])
    overall_after, strat_after = review_vs_late(dl["orders"], after_delivery_only=True)
    sl = sellers(fo, fi, dl["orders"])
    cat = categories(fo, fi, prod, dl["orders"])
    pay = payments(fo)
    for name, df in {"monthly_sales": ms, "delivery_by_month": dl["by_month"], "delivery_by_state": dl["by_state"],
                     "delivery_routes": dl["routes"], "review_vs_late": overall, "review_vs_late_by_days": strat,
                     "review_vs_late_after_delivery": overall_after, "review_vs_late_by_days_after_delivery": strat_after,
                     "seller_scorecard": sl, "category_performance": cat, "payment_mix": pay}.items():
        df.to_csv(OUT / f"{name}.csv", index=False)

    d = dl["orders"]
    ms_i = ms.set_index("month")
    jan_aug = lambda y: ms_i.loc[f"{y}-01":f"{y}-08"]  # noqa: E731
    st = dl["by_state"].set_index("state")
    ov = overall.set_index("is_late")
    s814 = strat.set_index("delivery_days").loc["8-14"]
    a = strat_after.set_index("delivery_days")
    ova = overall_after.set_index("is_late")
    late_d = d[d["is_late"]]
    bm = dl["by_month"].set_index("month")
    rt = dl["routes"].set_index(["seller_state", "customer_state"])
    bad = sl[(sl["delivered"] >= 50) & (sl["late_rate"] > 0.15)]
    fo_w = fo[fo["in_window"]]
    cust_orders = fo_w[fo_w["is_fulfilled"]].groupby("customer_unique_id").size()
    rec = pd.read_csv(OUT / "payment_reconciliation.csv")
    paid_not_items = rec[rec["status"] == "Payment but no items"]
    top10 = sl.head(int(len(sl) * 0.10))
    reliable = sl[sl["delivered"] >= 50]
    summary = {
        "orders_in_window": int(len(fo_w)),
        "fulfilled_orders": int(ms["orders"].sum()),
        "revenue_brl": round(float(ms["revenue"].sum()), 2),
        "freight_brl": round(float(ms["freight"].sum()), 2),
        "aov_brl": round(float(ms["revenue"].sum() / ms["orders"].sum()), 2),
        "revenue_jan_aug_2017": round(float(jan_aug(2017)["revenue"].sum()), 2),
        "revenue_jan_aug_2018": round(float(jan_aug(2018)["revenue"].sum()), 2),
        "orders_jan_aug_2017": int(jan_aug(2017)["orders"].sum()),
        "orders_jan_aug_2018": int(jan_aug(2018)["orders"].sum()),
        "peak_month": ms.loc[ms["orders"].idxmax(), "month"],
        "peak_month_orders": int(ms["orders"].max()),
        "oct_2017_orders": int(ms_i.loc["2017-10", "orders"]),
        "delivered_orders": int(len(d)),
        "late_rate": round(float(d["is_late"].mean()), 4),
        "median_delivery_days": round(float(d["delivery_days"].median()), 1),
        "median_promised_days": float(d["promised_days"].median()),
        "on_time_avg_review": round(float(ov.loc[False, "avg_review"]), 2),
        "late_avg_review": round(float(ov.loc[True, "avg_review"]), 2),
        "on_time_low_share": round(float(ov.loc[False, "low_review_share"]), 4),
        "late_low_share": round(float(ov.loc[True, "low_review_share"]), 4),
        "b8_14_on_time_low": float(s814["on_time_low_share"]),
        "b8_14_late_low": float(s814["late_low_share"]),
        "b8_14_p": float(s814["p_value"]),
        "late_reviews_before_delivery_share": round(float(late_d["review_before_delivery"].mean()), 4),
        "on_time_reviews_before_delivery_share": round(float(d.loc[~d["is_late"], "review_before_delivery"].mean()), 4),
        "after_on_time_low_share": round(float(ova.loc[False, "low_review_share"]), 4),
        "after_late_low_share": round(float(ova.loc[True, "low_review_share"]), 4),
        "after_on_time_avg_review": round(float(ova.loc[False, "avg_review"]), 2),
        "after_late_avg_review": round(float(ova.loc[True, "avg_review"]), 2),
        "after_b8_14": [float(a.loc["8-14", "on_time_low_share"]), float(a.loc["8-14", "late_low_share"]), float(a.loc["8-14", "p_value"])],
        "after_b15_21": [float(a.loc["15-21", "on_time_low_share"]), float(a.loc["15-21", "late_low_share"]), float(a.loc["15-21", "p_value"])],
        "after_b22_30": [float(a.loc["22-30", "on_time_low_share"]), float(a.loc["22-30", "late_low_share"]), float(a.loc["22-30", "p_value"])],
        "after_b0_7_late_orders": int(a.loc["0-7", "late_orders"]) if "0-7" in a.index else 0,
        "after_b0_7_p": float(a.loc["0-7", "p_value"]) if "0-7" in a.index else None,
        "promise_actual_late": {m: [float(bm.loc[m, "median_promised"]), round(float(bm.loc[m, "median_days"]), 1), float(bm.loc[m, "late_rate"])]
                                for m in ["2017-11", "2018-02", "2018-03", "2018-06"]},
        "route_sp_rj": [int(rt.loc[("SP", "RJ"), "delivered"]), float(rt.loc[("SP", "RJ"), "late_rate"]), float(rt.loc[("SP", "RJ"), "median_days"])],
        "route_sp_mg": [int(rt.loc[("SP", "MG"), "delivered"]), float(rt.loc[("SP", "MG"), "late_rate"]), float(rt.loc[("SP", "MG"), "median_days"])],
        "high_late_sellers_revenue_share": round(float(bad["revenue_share"].sum()), 4),
        "high_late_sellers_late_orders": int(round((bad["delivered"] * bad["late_rate"]).sum())),
        "all_late_orders": int(d["is_late"].sum()),
        "sp_late": float(st.loc["SP", "late_rate"]), "sp_orders": int(st.loc["SP", "delivered"]), "sp_days": float(st.loc["SP", "median_days"]),
        "rj_late": float(st.loc["RJ", "late_rate"]), "rj_orders": int(st.loc["RJ", "delivered"]), "rj_days": float(st.loc["RJ", "median_days"]),
        "rj_avg_review": round(float(st.loc["RJ", "avg_review"]), 2), "sp_avg_review": round(float(st.loc["SP", "avg_review"]), 2),
        "late_months_peak": dl["by_month"].nlargest(2, "late_rate")[["month", "late_rate"]].to_dict("records"),
        "sellers": int(len(sl)),
        "top10pct_sellers": int(len(top10)),
        "top10pct_revenue_share": round(float(top10["revenue_share"].sum()), 4),
        "sellers_50plus_delivered": int(len(reliable)),
        "sellers_50plus_late_over_15pct": int((reliable["late_rate"] > 0.15).sum()),
        "top_category": cat.iloc[0]["category"], "top_category_share": float(cat.iloc[0]["revenue_share"]),
        "top5_category_share": round(float(cat.head(5)["revenue_share"].sum()), 4),
        "customers": int(len(cust_orders)),
        "repeat_customer_share": round(float((cust_orders > 1).mean()), 4),
        "credit_card_share": float(pay.set_index("main_payment_type").loc["credit_card", "share"]),
        "boleto_share": float(pay.set_index("main_payment_type").loc["boleto", "share"]),
        "paid_no_items_orders": int(len(paid_not_items)),
        "paid_no_items_value": round(float(paid_not_items["payment_value"].sum()), 2),
    }
    (OUT / "kpi_summary.json").write_text(json.dumps(summary, indent=2, default=str))
    return summary


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, default=str))
