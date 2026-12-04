# Sales & Delivery Performance Intelligence

Sales and delivery analysis of Olist, a Brazilian e-commerce marketplace, using about 99,000 real orders from 2017–18. I loaded nine raw tables into a star-schema warehouse with Python, rebuilt every KPI in SQL to check it, and reported the results in Excel. A Power BI guide covers the dashboard.

The part I spent most time on was a simple question: do late deliveries cause bad reviews, or does waiting longer cause them? The first answer I got was wrong, and the section on findings explains why.

![Review vs late delivery](docs/images/review_vs_late.png)

## Questions

1. How fast are sales growing, and how big is the Black Friday peak?
2. How often are orders late, and why does that change from month to month?
3. Which regions have delivery problems?
4. How much do late deliveries hurt reviews, once waiting time is taken into account?
5. Do payments match what was ordered?

## Data

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) on Kaggle (CC BY-NC-SA 4.0). Real orders, anonymised, from 2016 to 2018. Amounts are in Brazilian reais (R$).

I used 8 of the 9 tables: 99,441 orders, 112,650 order items, 103,886 payments, 99,224 reviews, plus customers, sellers, products and category names (the geolocation table isn't needed). `src/download_data.py` downloads them and checks each file's SHA-256 checksum and row count. The raw files aren't stored in the repo.

The analysis covers orders placed between **January 2017 and August 2018**. The months before and after contain only 349 orders in total. Column descriptions are in [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md).

## Data model

```
                 dim_date
                    │
dim_customer ── fact_orders ── fact_order_items ── dim_product
                (1 row/order)   (1 row/item)    └─ dim_seller
```

The tables are defined in `sql/01_star_schema.sql` with primary and foreign keys. The load stops if a key doesn't match. The same tables are exported to `output/model/` for Power BI.

## Cleaning

| Problem | Rows | What I did |
|---|---:|---|
| Orders with more than one review | 547 | Kept the latest answered review |
| Products without a category | 610 | Category set to "unknown" |
| Categories missing from the translation table | 2 categories | Translated by hand |
| Delivered orders without a delivery date | 8 | Left out of delivery KPIs |
| Carrier hand-over before purchase / delivery before hand-over | 166 / 23 | Flagged; KPIs use purchase → delivery only |
| Orders outside Jan 2017 – Aug 2018 | 349 | Left out |
| Status "fulfilled" but no items | 5 | Not counted as orders (found when SQL and pandas disagreed) |

**Payments vs orders.** I compared each order's payments with its item value plus freight:
- **775 orders were paid (R$162,592) but have no items.** Almost all are "unavailable" or "canceled". These customers paid for something they never got, so it's worth checking they were refunded.
- **249 orders differ by more than R$1.** In 232 of them the customer paid more. These orders have a median of 6 instalments against 2 overall, so the extra is probably instalment interest. The data doesn't confirm this.

## Findings

**1. Sales more than doubled.** Revenue went from R$3.08M in Jan–Aug 2017 to R$7.34M in Jan–Aug 2018 (+138%), and orders from 22,562 to 53,530. Over the whole period there were 97,905 fulfilled orders, R$13.45M of revenue and an average order of R$137.37. November 2017 (Black Friday) had 7,421 orders, 63% more than October (4,547).

![Monthly revenue and late rate](docs/images/monthly_revenue_late_rate.png)

**2. Whether an order is late depends mostly on the promise.** Orders arrive in a median of 10.2 days, while the promised date is a median of 24 days away, so only 6.8% are late. The late rate jumps when actual delivery time moves closer to the promise:
- **March 2018:** the median promise dropped to 22 days while orders were taking 13.4 days, and 19.0% arrived late.
- **June 2018:** the promise was 28 days, orders took 8.0, and only 1.2% were late.
- **November 2017 and February 2018:** delivery time went up (Black Friday, then February), and the late rate rose to 12.4% and 14.1%.

The data doesn't say why delivery slowed in February 2018. That would need carrier data.

![Promise vs actual](docs/images/promise_vs_actual.png)

**3. Rio de Janeiro has a transport problem, not a promise problem.** Rio is the second-largest market (12,310 delivered orders), and 12.1% of its orders are late, against 4.5% in São Paulo. To check whether that is just distance or seller location, I compared orders shipped by São Paulo sellers:
- **To Rio:** a 25-day promise, and 14.1% late.
- **To neighbouring Minas Gerais:** a similar 24-day promise, and 5.3% late.

Delivery to Rio also takes longer: a median of 12.8 days against 10.8.

![Late rate by state](docs/images/late_rate_by_state.png)

**4. Late orders get worse reviews, but most of the damage happens before the order arrives.** On a first look the gap is huge: late orders average 2.27 stars against 4.29, and 62.4% of them get 1–2 stars against 9.2%. But **74.5% of late orders were reviewed before they arrived**, so many of these reviews are "my order hasn't come" complaints. For on-time orders that figure is 0.25%.

Counting only reviews written after delivery, and comparing orders that took the same number of days:
- **15–21 days:** 23.1% of late orders got 1–2 stars, against 10.7% of on-time ones (p = 1.5e-11).
- **8–14 days:** 14.3% against 8.8% (p = 0.007).
- **0–7 days:** there are only 46 late orders, too few to say anything.

So even after the parcel arrives, a missed date costs something. The bigger effect, though, is customers losing patience while they wait. That points to tracking updates and proactive messages for delayed orders, not only faster shipping.

**5. Late deliveries are a system problem, not a few bad sellers.** The 17 sellers with 50+ deliveries and a late rate above 15% account for 359 of 6,531 late orders and 1.8% of revenue. Fixing them helps, but the routes and the promise-setting matter more. Revenue itself is concentrated: the top 302 sellers (10%) bring 67.3%.

![Seller concentration](docs/images/seller_concentration.png)

**6. Almost no one buys twice.** Only 3.0% of customers ordered more than once in 20 months, so the first order is usually the only chance to make a good impression. 75.5% of orders are paid by credit card.

## Recommendations

1. **Set delivery dates by route,** using recent actual delivery times. Shortening promises across the board, as in March 2018, is what pushed the late rate to 19%.
2. **Tell customers early when an order is delayed.** Three quarters of the bad reviews on late orders were written before delivery.
3. **Look at the São Paulo → Rio route** (carriers, hand-over times). It is late almost three times as often as São Paulo → Minas Gerais.
4. **Add carrier capacity before Black Friday,** when delivery time and the late rate both rose.
5. **Check refunds on the 775 paid-but-unfulfilled orders** (R$162,592).

## Outputs

- `output/Sales_Delivery_Performance.xlsx`:
  - **Summary**
  - **Monthly_Sales:** `COUNTIFS`/`SUMIFS`/`AVERAGEIFS` with a chart
  - **Delivery_by_State**
  - **Review_vs_Late:** after-delivery reviews and all reviews, both as formulas
  - **Checks**
  - **Orders:** 99k-row data sheet
  - **Seller_Scorecard:** sellers late on more than 15% in red
  - **Categories, Payments, Data_Quality, Payment_Recon**
- `output/*.csv`, `output/kpi_summary.json` and `output/sql_results/`: every number in this README
- `output/model/`: star-schema tables for Power BI. Rebuilt by `run_all.py`, not stored in git.
- [`powerbi/POWER_BI_GUIDE.md`](powerbi/POWER_BI_GUIDE.md): relationships, DAX measures and page layout for the dashboard

## Run it

```bash
pip install -r requirements.txt
python src/run_all.py     # download (verified) → ETL → analysis → SQL check → Excel → charts
python -m pytest -q
```

## Tools

Python (pandas, NumPy, openpyxl, matplotlib), SQL in SQLite (star schema with keys, joins, CTEs, `CASE`, `RANK()` and running `SUM() OVER`), Excel (`COUNTIFS`, `SUMIFS`, `AVERAGEIFS`, `INDEX/MATCH`, conditional formatting), Power BI data model and DAX, pytest.

## How the numbers are checked

- `src/sql_warehouse.py` recalculates the monthly sales, the 27 states, both review comparisons, 3,029 sellers and 74 categories in SQL, and stops if anything differs from pandas.
- The Excel workbook recalculates the main tables with formulas. Its Checks sheet compares them with Python.
- The tests check the data model, and that every number quoted in this README matches the outputs.

## Limitations

- "Late" is measured against Olist's estimated date. How Olist sets that date isn't in the data.
- I can see that delivery slowed in Feb–Mar 2018 but not why.
- The Rio comparison controls for seller state and the promise, not for product size or carrier.
- Seller and category delivery KPIs use the order's first seller and its most expensive item's category.
- The Power BI dashboard isn't built yet. The guide has the steps, and the Excel Checks sheet has the numbers it should match.

## Folder structure

```
src/      config.py, download_data.py, etl.py, analysis.py, sql_warehouse.py,
          build_excel.py, make_charts.py, run_all.py
sql/      01_star_schema.sql … 07_paid_not_fulfilled.sql
output/   Excel workbook, CSV results, SQL results, kpi_summary.json
docs/     METHOD.md, DATA_DICTIONARY.md, charts
powerbi/  POWER_BI_GUIDE.md
tests/    pytest checks
```

## Data credit

Olist and André Sionek, *Brazilian E-Commerce Public Dataset by Olist*, Kaggle, 2018. CC BY-NC-SA 4.0.
