"""ETL: raw Olist tables -> cleaned star schema + data-quality log.

Star schema (output/model/*.csv, also loaded into SQLite by sql_load.py):
  dim_date, dim_customer, dim_seller, dim_product
  fact_orders       one row per order (status, dates, delivery, payment, review)
  fact_order_items  one row per order item (price, freight, product, seller)

Other outputs:
  output/data_quality_log.csv     every check and how many rows it affected
  output/payment_reconciliation.csv  orders where payments and item totals differ
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from config import FIRST_MONTH, LAST_MONTH, MODEL_DIR, OUT, RAW_DIR

REGION = {  # Brazilian macro-regions (IBGE)
    "North": ["AC", "AP", "AM", "PA", "RO", "RR", "TO"],
    "Northeast": ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"],
    "Center-West": ["DF", "GO", "MT", "MS"],
    "Southeast": ["ES", "MG", "RJ", "SP"],
    "South": ["PR", "RS", "SC"],
}
STATE_REGION = {s: r for r, states in REGION.items() for s in states}
MISSING_TRANSLATIONS = {  # 2 categories missing from the official translation table
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "portable_kitchen_food_processors",
}
NOT_FULFILLED = {"canceled", "unavailable"}


def read(name: str, **kw) -> pd.DataFrame:
    return pd.read_csv(RAW_DIR / f"{name}.csv.gz", **kw)


def main() -> dict:
    log: list[dict] = []

    def note(table: str, check: str, rows: int, action: str) -> None:
        log.append({"table": table, "check": check, "rows_affected": int(rows), "action": action})

    ts = ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
          "order_delivered_customer_date", "order_estimated_delivery_date"]
    orders = read("olist_orders_dataset", parse_dates=ts)
    items = read("olist_order_items_dataset", parse_dates=["shipping_limit_date"])
    pays = read("olist_order_payments_dataset")
    reviews = read("olist_order_reviews_dataset", parse_dates=["review_creation_date", "review_answer_timestamp"])
    customers = read("olist_customers_dataset", dtype={"customer_zip_code_prefix": str})
    sellers = read("olist_sellers_dataset", dtype={"seller_zip_code_prefix": str})
    products = read("olist_products_dataset")
    trans = read("product_category_name_translation")

    # ------------------------------------------------------------------ reviews: one per order
    multi = (reviews.groupby("order_id").size() > 1).sum()
    reviews = reviews.sort_values("review_answer_timestamp").drop_duplicates("order_id", keep="last")
    note("reviews", "Orders with more than one review", multi, "Kept the latest answered review")
    # (reviews written before delivery are flagged in fact_orders.review_before_delivery)

    # ------------------------------------------------------------------ products / categories
    t = dict(zip(trans["product_category_name"], trans["product_category_name_english"]))
    t.update(MISSING_TRANSLATIONS)
    untranslated = products["product_category_name"].notna() & ~products["product_category_name"].isin(t)
    assert not untranslated.any(), "new untranslated category found"
    note("products", "Categories missing from the translation table", products["product_category_name"].isin(MISSING_TRANSLATIONS).sum(), "Translated manually (2 categories)")
    note("products", "Products without a category", products["product_category_name"].isna().sum(), "Category set to 'unknown'")
    dim_product = pd.DataFrame({
        "product_id": products["product_id"],
        "category": products["product_category_name"].map(t).fillna("unknown"),
        "weight_g": products["product_weight_g"],
        "photos": products["product_photos_qty"],
    })

    # ------------------------------------------------------------------ order date checks
    delivered = orders["order_status"] == "delivered"
    note("orders", "Delivered status but no delivery date", (delivered & orders["order_delivered_customer_date"].isna()).sum(), "Excluded from delivery KPIs")
    note("orders", "Not delivered but has a delivery date", (~delivered & orders["order_delivered_customer_date"].notna()).sum(), "Kept; status is used, delivery date ignored")
    carrier_early = orders["order_delivered_carrier_date"] < orders["order_purchase_timestamp"]
    note("orders", "Handed to carrier before purchase time", carrier_early.sum(), "Flagged; carrier date not used in KPIs")
    deliv_before_carrier = orders["order_delivered_customer_date"] < orders["order_delivered_carrier_date"]
    note("orders", "Delivered to customer before handed to carrier", deliv_before_carrier.sum(), "Flagged; delivery KPIs use purchase -> delivery only")
    month = orders["order_purchase_timestamp"].dt.strftime("%Y-%m")
    in_window = month.between(FIRST_MONTH, LAST_MONTH)
    note("orders", f"Purchased outside {FIRST_MONTH} to {LAST_MONTH} (thin months)", (~in_window).sum(), "Excluded from all KPIs")

    # ------------------------------------------------------------------ payment reconciliation
    item_tot = items.groupby("order_id").agg(items_value=("price", "sum"), freight_value=("freight_value", "sum"), items=("order_item_id", "size"))
    pay_tot = pays.groupby("order_id").agg(payment_value=("payment_value", "sum"), installments=("payment_installments", "max"))
    main_type = (pays.sort_values("payment_value", ascending=False).drop_duplicates("order_id").set_index("order_id")["payment_type"])
    rec = item_tot.join(pay_tot, how="outer")
    rec["difference"] = (rec["payment_value"] - rec["items_value"] - rec["freight_value"]).round(2)
    rec["status"] = np.select(
        [rec["items_value"].isna(), rec["payment_value"].isna(), rec["difference"].abs() > 1.0],
        ["Payment but no items", "Items but no payment", "Difference > R$1"],
        default="Matched",
    )
    rec = rec.join(orders.set_index("order_id")["order_status"])
    for s, n in rec["status"].value_counts().items():
        note("payments", f"Payment reconciliation: {s}", n, "Report only; revenue uses item prices")
    rec[rec["status"] != "Matched"].reset_index().to_csv(OUT / "payment_reconciliation.csv", index=False)

    # ------------------------------------------------------------------ fact_orders
    fo = orders.join(item_tot, on="order_id").join(pay_tot, on="order_id")
    fo["main_payment_type"] = fo["order_id"].map(main_type)
    fo = fo.merge(reviews[["order_id", "review_score", "review_creation_date"]], on="order_id", how="left")
    fo["purchase_date"] = fo["order_purchase_timestamp"].dt.normalize()
    fo["month"] = month
    fo["is_fulfilled"] = ~fo["order_status"].isin(NOT_FULFILLED)
    ok_delivery = (fo["order_status"] == "delivered") & fo["order_delivered_customer_date"].notna()
    fo["delivery_measured"] = ok_delivery
    fo["delivery_days"] = np.where(ok_delivery, (fo["order_delivered_customer_date"] - fo["order_purchase_timestamp"]).dt.total_seconds() / 86400, np.nan).round(2)
    fo["promised_days"] = (fo["order_estimated_delivery_date"] - fo["purchase_date"]).dt.days
    # Late = delivered on a calendar day after the estimated delivery date
    days_late = (fo["order_delivered_customer_date"].dt.normalize() - fo["order_estimated_delivery_date"]).dt.days
    fo["is_late"] = np.where(ok_delivery, (days_late > 0).astype(float), np.nan)  # 1.0 / 0.0 / blank
    fo["days_late"] = np.where(ok_delivery, days_late.clip(lower=0), np.nan)
    # Reviews can be written before the order arrives (customers complaining it has not come yet)
    fo["review_before_delivery"] = np.where(
        ok_delivery & fo["review_creation_date"].notna(),
        (fo["review_creation_date"] < fo["order_delivered_customer_date"].dt.normalize()).astype(float), np.nan)
    fo["date_flag"] = np.select([carrier_early, deliv_before_carrier], ["carrier_before_purchase", "delivered_before_carrier"], default="")
    fo["in_window"] = in_window
    fo = fo.merge(customers[["customer_id", "customer_unique_id"]], on="customer_id", how="left")
    fact_orders = fo[[
        "order_id", "customer_id", "customer_unique_id", "order_status", "is_fulfilled", "in_window", "purchase_date", "month",
        "order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date",
        "items", "items_value", "freight_value", "payment_value", "installments", "main_payment_type",
        "delivery_measured", "delivery_days", "promised_days", "is_late", "days_late", "review_score",
        "review_before_delivery", "date_flag",
    ]].rename(columns={"order_purchase_timestamp": "purchase_ts", "order_delivered_customer_date": "delivered_ts",
                       "order_estimated_delivery_date": "estimated_date"})

    # ------------------------------------------------------------------ fact_order_items
    fi = items.merge(orders[["order_id", "customer_id", "order_status"]], on="order_id")
    fi["purchase_date"] = fi["order_id"].map(fact_orders.set_index("order_id")["purchase_date"])
    fact_items = fi[["order_id", "order_item_id", "product_id", "seller_id", "customer_id", "purchase_date", "price", "freight_value"]]

    # ------------------------------------------------------------------ dimensions
    dim_customer = customers.rename(columns={"customer_city": "city", "customer_state": "state", "customer_zip_code_prefix": "zip_prefix"})
    dim_customer["region"] = dim_customer["state"].map(STATE_REGION)
    dim_seller = sellers.rename(columns={"seller_city": "city", "seller_state": "state", "seller_zip_code_prefix": "zip_prefix"})
    dim_seller["region"] = dim_seller["state"].map(STATE_REGION)
    assert dim_customer["region"].notna().all() and dim_seller["region"].notna().all(), "unknown state"
    dates = pd.date_range(fact_orders["purchase_date"].min(), fact_orders["purchase_date"].max(), freq="D")
    dim_date = pd.DataFrame({"date": dates, "year": dates.year, "month_num": dates.month, "month": dates.strftime("%Y-%m"),
                             "month_name": dates.strftime("%b"), "quarter": "Q" + dates.quarter.astype(str),
                             "weekday": dates.strftime("%a"), "is_weekend": dates.dayofweek >= 5})

    # ------------------------------------------------------------------ integrity checks
    assert fact_orders["order_id"].is_unique
    assert fact_items["product_id"].isin(dim_product["product_id"]).all()
    assert fact_items["seller_id"].isin(dim_seller["seller_id"]).all()
    assert fact_orders["customer_id"].isin(dim_customer["customer_id"]).all()

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in {"dim_date": dim_date, "dim_customer": dim_customer, "dim_seller": dim_seller, "dim_product": dim_product,
                     "fact_orders": fact_orders, "fact_order_items": fact_items}.items():
        df.to_csv(MODEL_DIR / f"{name}.csv", index=False)
    pd.DataFrame(log).to_csv(OUT / "data_quality_log.csv", index=False)
    summary = {"orders": len(fact_orders), "orders_in_window": int(in_window.sum()), "items": len(fact_items)}
    print(pd.DataFrame(log).to_string(index=False))
    return summary


if __name__ == "__main__":
    print(main())
