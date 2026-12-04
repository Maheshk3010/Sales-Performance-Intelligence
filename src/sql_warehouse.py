"""Build the SQLite warehouse from the star-schema CSVs, run every query in sql/,
and check the SQL results against the pandas results.

Run after etl.py and analysis.py:  python src/sql_warehouse.py
Writes output/olist_warehouse.sqlite (not stored in git) and output/sql_results/*.csv
"""

import sqlite3

import numpy as np
import pandas as pd

from config import DB_PATH, MODEL_DIR, OUT, ROOT

SQL = ROOT / "sql"
LOAD_ORDER = ["dim_date", "dim_customer", "dim_seller", "dim_product", "fact_orders", "fact_order_items"]


def build() -> sqlite3.Connection:
    DB_PATH.unlink(missing_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.executescript((SQL / "01_star_schema.sql").read_text())
    for t in LOAD_ORDER:
        df = pd.read_csv(MODEL_DIR / f"{t}.csv")
        for col in df.columns:
            if df[col].dtype == bool:
                df[col] = df[col].astype(int)
        df.to_sql(t, con, if_exists="append", index=False)
    bad_fk = con.execute("PRAGMA foreign_key_check").fetchall()
    assert not bad_fk, f"foreign key violations: {bad_fk[:5]}"
    return con


def main() -> None:
    con = build()
    res_dir = OUT / "sql_results"
    res_dir.mkdir(exist_ok=True)
    res = {f.stem: pd.read_sql(f.read_text(), con) for f in sorted(SQL.glob("0[2-9]_*.sql"))}
    for k, v in res.items():
        v.to_csv(res_dir / f"{k}.csv", index=False)
    con.close()

    ms = pd.read_csv(OUT / "monthly_sales.csv")
    sq = res["02_monthly_sales"]
    for col in ["orders", "customers", "items"]:
        assert (ms[col].values == sq[col].values).all(), col
    for col in ["revenue", "freight", "aov", "cancel_or_unavailable_rate"]:
        assert np.allclose(ms[col], sq[col], atol=0.011), col

    st = pd.read_csv(OUT / "delivery_by_state.csv").merge(res["03_delivery_by_state"], on=["state", "region"], suffixes=("", "_sql"))
    assert len(st) == 27 and (st["delivered"] == st["delivered_sql"]).all()
    assert np.allclose(st["late_rate"], st["late_rate_sql"], atol=1e-4)

    rv = pd.read_csv(OUT / "review_vs_late_by_days.csv").set_index("delivery_days")
    ra = pd.read_csv(OUT / "review_vs_late_by_days_after_delivery.csv").set_index("delivery_days")
    sr = res["04_review_vs_late_by_days"].set_index(["delivery_band", "is_late"])
    for band, row in rv.iterrows():
        assert sr.loc[(band, 1.0), "orders"] == row["late_orders"]
        assert sr.loc[(band, 0.0), "orders"] == row["on_time_orders"]
        assert abs(sr.loc[(band, 1.0), "low_review_share"] - row["late_low_share"]) < 1e-4
    for band, row in ra.iterrows():
        assert sr.loc[(band, 1.0), "orders_after_delivery"] == row["late_orders"]
        assert sr.loc[(band, 0.0), "orders_after_delivery"] == row["on_time_orders"]
        assert abs(sr.loc[(band, 1.0), "low_review_share_after_delivery"] - row["late_low_share"]) < 1e-4

    sc = pd.read_csv(OUT / "seller_scorecard.csv").merge(res["05_seller_concentration"], on="seller_id", suffixes=("", "_sql"))
    assert len(sc) == len(res["05_seller_concentration"])
    assert np.allclose(sc["revenue"], sc["revenue_sql"], atol=0.01)
    assert np.allclose(sc["cum_revenue_share"], sc["cum_revenue_share_sql"], atol=1e-3)

    cat = pd.read_csv(OUT / "category_performance.csv").merge(res["06_category_performance"], on="category", suffixes=("", "_sql"))
    assert np.allclose(cat["revenue"], cat["revenue_sql"], atol=0.01)

    paid = res["07_paid_not_fulfilled"]
    rec = pd.read_csv(OUT / "payment_reconciliation.csv")
    assert paid["orders"].sum() == (rec["status"] == "Payment but no items").sum()
    print(f"SQL warehouse built ({DB_PATH.name}); foreign keys valid; monthly sales, 27 states, review bands (all and after-delivery), "
          f"{len(sc):,} sellers and {len(cat)} categories match pandas.")


if __name__ == "__main__":
    main()
