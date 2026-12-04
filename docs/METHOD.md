# Method and definitions

## Analysis window
Orders purchased from 1 Jan 2017 to 31 Aug 2018 (20 full months). Sep–Dec 2016 has only 329 orders, and Sep–Oct 2018 only 20 (the data ends in October 2018), so 349 orders are outside the window.

## Orders and revenue
- **Fulfilled order**: status is not `canceled` or `unavailable`, and the order has at least one item. Five orders have a fulfilled status but no items; they carry no revenue and are left out. The SQL cross-check found these.
- **Revenue**: sum of item prices of fulfilled orders, in Brazilian reais (R$). Freight is reported separately and not included.
- **AOV**: revenue ÷ fulfilled orders.
- **Cancelled / unavailable rate**: 1 − fulfilled orders ÷ all orders in the window.

## Delivery
- **Delivered order**: status `delivered` with a customer delivery date (8 delivered orders have no date and are excluded).
- **Delivery days**: delivery timestamp − purchase timestamp, in days.
- **Promised days**: estimated delivery date − purchase date.
- **Late**: delivered on a calendar day after the estimated delivery date.
- The carrier hand-over date is not used: in 166 orders it is earlier than the purchase time, and in 23 orders the customer delivery comes before the carrier hand-over. These are flagged in `fact_orders.date_flag`.

## Reviews
- One review per order. 547 orders have two or more reviews, and the latest answered one is kept.
- **Low review** = 1 or 2 stars.

## Late delivery vs reviews
A plain comparison of late and on-time orders mixes three things:
1. **Waiting longer.** Late orders also take more days.
2. **The missed date itself.**
3. **When the review was written.** Olist asks for a review around the estimated delivery date, so a customer whose order is late often reviews it before it arrives. 74.5% of late orders' reviews were written before delivery, against 0.25% for on-time orders (`fact_orders.review_before_delivery`).

To separate these, orders are grouped by how many days delivery took (0–7, 8–14, 15–21, 22–30, 31+). Inside each group, late and on-time orders are compared on the share of 1–2 star reviews, with a two-proportion z-test. This is done twice, with all reviews and with reviews written after delivery only. The second is the fair comparison of "same wait, missed date or not" (`output/review_vs_late_by_days_after_delivery.csv`). The 0–7 day group has too few late orders for a conclusion in either version.

## Promise vs actual delivery time
For each month: median promised days (estimated date − purchase date), median actual days and late rate (`output/delivery_by_month.csv`). This shows that the late rate rises when actual delivery time comes close to the promise, either because delivery slowed (Nov 2017, Feb 2018) or because the promise was shortened (Mar 2018).

## Route comparison
To check whether Rio de Janeiro's late rate is just a matter of distance or seller location, orders shipped by São Paulo sellers to Rio are compared with orders from São Paulo sellers to Minas Gerais. Minas Gerais is a neighbouring state with a similar median promise (24 vs 25 days). Seller state = state of the order's first seller (`output/delivery_routes.csv`). Product size and carrier are not controlled for.

## Sellers and categories
- Seller revenue = item prices of fulfilled orders sold by that seller.
- Seller and category delivery KPIs use the seller of the order's first item and the category of its most expensive item. Orders with several sellers are rare, so this does not change the results noticeably.
- "Sellers with 50+ deliveries late on more than 15%" counts sellers with at least 50 delivered orders. Smaller sellers are left out so that a few late orders don't produce extreme rates. These 17 sellers account for 359 of 6,531 late orders, so late delivery is mainly a route and promise-setting issue.

## Payment reconciliation
For every order: sum of payments vs items + freight. Results are in `output/payment_reconciliation.csv`:
- **Payment but no items** (775): almost all `unavailable` (603) or `canceled` (164) orders. The customer paid, the order was never fulfilled, so refunds should be checked.
- **Difference > R$1** (249): in 232 of them the payment is higher. These orders have a median of 6 instalments against 2 overall, which points to instalment interest. This is a likely explanation, not a confirmed one.

## Star schema
Dimensions: `dim_date`, `dim_customer`, `dim_seller`, `dim_product`. Facts: `fact_orders` (order grain) and `fact_order_items` (item grain). Primary and foreign keys are declared in `sql/01_star_schema.sql`, and the load fails if any foreign key is broken.

## How the results are checked
- `src/sql_warehouse.py` rebuilds the KPIs in SQL. Monthly sales, 27 states, every review band, 3,029 sellers and 74 categories must match pandas.
- The Excel workbook recalculates monthly sales, state delivery and the review bands with formulas over the Orders sheet. Its Checks sheet compares them with Python.
- `tests/` checks consistency and that every number in the README matches `output/kpi_summary.json`.
