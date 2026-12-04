"""Charts for the README, generated from the analysis outputs."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import IMG, OUT

SOURCE = "Data: Brazilian E-Commerce Public Dataset by Olist (Kaggle). Orders purchased Jan 2017 – Aug 2018."
BLUE, LIGHT, RED = "#1f4e79", "#9cc3e6", "#c0504d"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name):
    fig.text(0.01, 0.005, SOURCE, fontsize=7, color="#666")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(IMG / name, dpi=150)
    plt.close(fig)


def main():
    IMG.mkdir(parents=True, exist_ok=True)
    labels = lambda ms: [pd.Period(m, "M").strftime("%b %y") for m in ms]  # noqa: E731

    # 1. Monthly revenue and late rate
    ms = pd.read_csv(OUT / "monthly_sales.csv")
    dm = pd.read_csv(OUT / "delivery_by_month.csv")
    fig, ax = plt.subplots(figsize=(10, 4.2))
    x = np.arange(len(ms))
    ax.bar(x, ms["revenue"] / 1e3, color=LIGHT, label="Revenue (R$ thousand)")
    ax.set_ylabel("Revenue (R$ thousand)")
    ax.set_xticks(x, labels(ms["month"]), rotation=90)
    i = ms["orders"].idxmax()
    ax.annotate("Black Friday", (i, ms.loc[i, "revenue"] / 1e3), textcoords="offset points", xytext=(0, 4), ha="center", fontsize=8)
    ax2 = ax.twinx()
    ax2.plot(x, dm["late_rate"] * 100, color=RED, marker="o", ms=3, label="Late delivery rate (%)")
    ax2.set_ylabel("Late delivery rate (%)")
    ax2.spines["right"].set_visible(True)
    ax2.set_ylim(0, 25)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left")
    ax.set_title("Monthly revenue and late-delivery rate")
    save(fig, "monthly_revenue_late_rate.png")

    # 2. Low-review share, same delivery time: after-delivery reviews vs all reviews
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, (fname, title) in zip(axes, [
        ("review_vs_late_by_days_after_delivery.csv", "Reviews written after the order arrived"),
        ("review_vs_late_by_days.csv", "All reviews (incl. written while still waiting)"),
    ]):
        rv = pd.read_csv(OUT / fname)
        x = np.arange(len(rv))
        ax.bar(x - 0.2, rv["on_time_low_share"] * 100, 0.4, color=BLUE, label="Arrived by the promised date")
        ax.bar(x + 0.2, rv["late_low_share"] * 100, 0.4, color=RED, label="Arrived after the promised date")
        for j, (a, b) in enumerate(zip(rv["on_time_low_share"], rv["late_low_share"])):
            ax.text(j - 0.2, a * 100 + 1, f"{a:.0%}", ha="center", fontsize=7)
            ax.text(j + 0.2, b * 100 + 1, f"{b:.0%}", ha="center", fontsize=7)
        ax.set_xticks(x, [f"{d}\nlate n={n:,}" for d, n in zip(rv["delivery_days"], rv["late_orders"])], fontsize=8)
        ax.set_xlabel("Days from purchase to delivery")
        ax.set_title(title, fontsize=9)
    axes[0].set_ylabel("% of orders with a 1–2 star review")
    axes[0].legend(loc="upper left", fontsize=8)
    fig.suptitle("Late vs on-time orders that took the same time to arrive", fontsize=10)
    save(fig, "review_vs_late.png")

    # 2b. Promise vs actual delivery time, and late rate, by month
    dm = pd.read_csv(OUT / "delivery_by_month.csv")
    fig, ax = plt.subplots(figsize=(10, 4.8))
    x = np.arange(len(dm))
    ax.plot(x, dm["median_promised"], color=BLUE, marker="o", ms=3, label="Promised days (median)")
    ax.plot(x, dm["median_days"], color=LIGHT, marker="o", ms=3, lw=2, label="Actual days (median)")
    ax.set_ylabel("Days")
    ax.set_ylim(0, dm["median_promised"].max() + 4)
    ax.set_xticks(x, labels(dm["month"]), rotation=90)
    ax2 = ax.twinx()
    ax2.bar(x, dm["late_rate"] * 100, color=RED, alpha=0.35, label="Late rate (%)")
    ax2.set_ylabel("Late rate (%)")
    ax2.spines["right"].set_visible(True)
    ax2.set_ylim(0, 40)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=3, fontsize=8, frameon=False)
    ax.set_title("Late rate rises when actual delivery time gets close to the promise")
    save(fig, "promise_vs_actual.png")

    # 3. Late rate by state (states with 1,000+ delivered orders)
    st = pd.read_csv(OUT / "delivery_by_state.csv")
    st = st[st["delivered"] >= 1000].sort_values("late_rate")
    fig, ax = plt.subplots(figsize=(8, 5))
    colors = [RED if s == "RJ" else BLUE for s in st["state"]]
    ax.barh(st["state"], st["late_rate"] * 100, color=colors)
    for y, (r, n) in enumerate(zip(st["late_rate"], st["delivered"])):
        ax.text(r * 100 + 0.2, y, f"{r:.1%}  ({n:,} orders)", va="center", fontsize=7)
    ax.set_xlabel("Late delivery rate (%)")
    ax.set_title("Late delivery rate by customer state (states with 1,000+ orders)")
    save(fig, "late_rate_by_state.png")

    # 4. Seller concentration (Pareto)
    sl = pd.read_csv(OUT / "seller_scorecard.csv")
    fig, ax = plt.subplots(figsize=(8, 4))
    share_sellers = np.arange(1, len(sl) + 1) / len(sl) * 100
    ax.plot(share_sellers, sl["cum_revenue_share"] * 100, color=BLUE)
    k = int(len(sl) * 0.1)
    v = sl["cum_revenue_share"].iloc[k - 1] * 100
    ax.axvline(10, color="#999", ls="--", lw=1)
    ax.annotate(f"Top 10% of sellers = {v:.0f}% of revenue", (10, v), textcoords="offset points", xytext=(10, -15), fontsize=8)
    ax.set_xlabel("% of sellers (ranked by revenue)")
    ax.set_ylabel("Cumulative % of revenue")
    ax.set_title(f"Seller concentration ({len(sl):,} sellers)")
    save(fig, "seller_concentration.png")
    print("charts saved to docs/images/")


if __name__ == "__main__":
    main()
