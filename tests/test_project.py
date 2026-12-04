"""Run with  python -m pytest -q  after src/run_all.py."""

import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
MODEL = OUT / "model"


@pytest.fixture(scope="module")
def kpi():
    return json.loads((OUT / "kpi_summary.json").read_text())


@pytest.fixture(scope="module")
def fo():
    return pd.read_csv(MODEL / "fact_orders.csv")


def test_star_schema_keys(fo):
    fi = pd.read_csv(MODEL / "fact_order_items.csv")
    assert fo["order_id"].is_unique
    assert not fi.duplicated(["order_id", "order_item_id"]).any()
    assert fi["order_id"].isin(fo["order_id"]).all()
    for dim, key, fact in [("dim_product", "product_id", fi), ("dim_seller", "seller_id", fi), ("dim_customer", "customer_id", fo)]:
        assert fact[key].isin(pd.read_csv(MODEL / f"{dim}.csv")[key]).all(), dim


def test_late_flag_is_clean(fo):
    d = fo[fo["delivery_measured"]]
    assert set(d["is_late"].unique()) <= {0.0, 1.0}
    assert fo.loc[~fo["delivery_measured"], "is_late"].isna().all()


def test_monthly_sales_add_up(kpi):
    ms = pd.read_csv(OUT / "monthly_sales.csv")
    assert len(ms) == 20
    assert ms["orders"].sum() == kpi["fulfilled_orders"]
    assert abs(ms["revenue"].sum() - kpi["revenue_brl"]) < 0.05


def test_review_bands_cover_delivered_orders(fo, kpi):
    rv = pd.read_csv(OUT / "review_vs_late_by_days.csv")
    d = fo[fo["in_window"] & fo["delivery_measured"] & fo["review_score"].notna()]
    assert rv["on_time_orders"].sum() + rv["late_orders"].sum() == len(d)


def test_seller_shares(kpi):
    s = pd.read_csv(OUT / "seller_scorecard.csv")
    assert abs(s["revenue_share"].sum() - 1) < 1e-3
    assert s["cum_revenue_share"].is_monotonic_increasing


def test_payment_reconciliation_counts():
    log = pd.read_csv(OUT / "data_quality_log.csv")
    rec_rows = log[log["check"].str.startswith("Payment reconciliation")]["rows_affected"].sum()
    # every order that has items or payments is classified exactly once
    fo = pd.read_csv(MODEL / "fact_orders.csv")
    assert rec_rows == (fo["items"].notna() | fo["payment_value"].notna()).sum()
    rec = pd.read_csv(OUT / "payment_reconciliation.csv")
    assert set(rec["status"]) == {"Payment but no items", "Difference > R$1", "Items but no payment"}


def test_readme_numbers_match_outputs(kpi):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    pct = lambda x: f"{x * 100:.1f}%"  # noqa: E731
    pal = kpi["promise_actual_late"]
    expected = [
        f"{kpi['fulfilled_orders']:,}", f"R${kpi['revenue_brl'] / 1e6:.2f}M", f"R${kpi['aov_brl']:.2f}",
        f"R${kpi['revenue_jan_aug_2017'] / 1e6:.2f}M", f"R${kpi['revenue_jan_aug_2018'] / 1e6:.2f}M",
        f"{kpi['orders_jan_aug_2017']:,} to {kpi['orders_jan_aug_2018']:,}",
        f"{kpi['peak_month_orders']:,} orders", f"October ({kpi['oct_2017_orders']:,})",
        pct(kpi["late_rate"]), f"{kpi['median_delivery_days']:.1f} days", f"{kpi['median_promised_days']:.0f} days",
        f"dropped to {pal['2018-03'][0]:.0f} days", f"taking {pal['2018-03'][1]} days", f"{pal['2018-03'][2] * 100:.1f}% arrived late",
        f"promise was {pal['2018-06'][0]:.0f} days", f"took {pal['2018-06'][1]}", f"only {pal['2018-06'][2] * 100:.1f}% were late",
        pct(pal["2017-11"][2]), pct(pal["2018-02"][2]),
        f"{kpi['rj_orders']:,} delivered orders", pct(kpi["rj_late"]), pct(kpi["sp_late"]),
        pct(kpi["route_sp_rj"][1]), pct(kpi["route_sp_mg"][1]),
        f"{kpi['route_sp_rj'][2]:.1f} days against {kpi['route_sp_mg'][2]:.1f}",
        f"{kpi['late_avg_review']:.2f} stars against {kpi['on_time_avg_review']:.2f}",
        pct(kpi["late_low_share"]), pct(kpi["on_time_low_share"]),
        pct(kpi["late_reviews_before_delivery_share"]), f"{kpi['on_time_reviews_before_delivery_share'] * 100:.2f}%",
        f"{kpi['after_b15_21'][1] * 100:.1f}% of late orders got 1–2 stars, against {kpi['after_b15_21'][0] * 100:.1f}%",
        f"p = {kpi['after_b15_21'][2]:.2g}".replace("e-", "e-"),
        f"{kpi['after_b8_14'][1] * 100:.1f}% against {kpi['after_b8_14'][0] * 100:.1f}% (p = {kpi['after_b8_14'][2]:.3f})",
        f"only {kpi['after_b0_7_late_orders']} late orders",
        f"{kpi['sellers_50plus_late_over_15pct']} sellers", f"{kpi['high_late_sellers_late_orders']} of {kpi['all_late_orders']:,} late orders",
        pct(kpi["high_late_sellers_revenue_share"]),
        f"top {kpi['top10pct_sellers']} sellers", pct(kpi["top10pct_revenue_share"]),
        pct(kpi["repeat_customer_share"]), pct(kpi["credit_card_share"]),
        f"{kpi['paid_no_items_orders']} orders", f"R${kpi['paid_no_items_value']:,.0f}",
    ]
    missing = [e for e in expected if e not in readme]
    assert not missing, f"README out of date: {missing}"


def test_after_delivery_comparison_is_consistent(kpi):
    a = pd.read_csv(OUT / "review_vs_late_by_days_after_delivery.csv")
    b = pd.read_csv(OUT / "review_vs_late_by_days.csv")
    assert (a["late_orders"].values <= b["late_orders"].values).all()
    assert kpi["late_reviews_before_delivery_share"] > 0.5 > kpi["on_time_reviews_before_delivery_share"]
