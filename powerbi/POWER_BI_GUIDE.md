# Power BI dashboard — build guide

There is no `.pbix` in this repository yet. This guide builds the dashboard from the star-schema tables that `python src/run_all.py` writes to `output/model/`. Expect about 2–3 hours of work.

## 1. Load the tables
Power BI Desktop → **Get data → Text/CSV**, then load each file from `output/model/`:

| Table | Grain | Rows |
|---|---|---:|
| `fact_orders` | one order | 99,441 |
| `fact_order_items` | one item in an order | 112,650 |
| `dim_customer` | one customer_id (one per order in Olist) | 99,441 |
| `dim_seller` | one seller | 3,095 |
| `dim_product` | one product | 32,951 |
| `dim_date` | one calendar day | 2016-09-04 to 2018-10-17 |

In Power Query, set the types: `purchase_date` and `dim_date[date]` → Date; `purchase_ts`, `delivered_ts` → Date/Time; `is_late`, `review_score`, `delivery_days` → Decimal number; `in_window`, `is_fulfilled`, `delivery_measured` → True/False. Mark `dim_date` as the date table (**Table tools → Mark as date table**, column `date`).

## 2. Relationships (Model view)

```
dim_date[date]            1 ──* fact_orders[purchase_date]
dim_customer[customer_id] 1 ──* fact_orders[customer_id]
fact_orders[order_id]     1 ──* fact_order_items[order_id]
dim_product[product_id]   1 ──* fact_order_items[product_id]
dim_seller[seller_id]     1 ──* fact_order_items[seller_id]
```
Single-direction filters, from dimension to fact. Keep the `fact_orders` → `fact_order_items` filter single-direction too. For seller- or category-level delivery measures, use the measures below; they move the filter through the items table.

## 3. Measures (DAX)

```DAX
// Base filter: Jan 2017 - Aug 2018 window, fulfilled orders that have items
Orders In Window = CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[in_window] = TRUE () )

Fulfilled Orders =
CALCULATE (
    COUNTROWS ( fact_orders ),
    fact_orders[in_window] = TRUE (),
    fact_orders[is_fulfilled] = TRUE (),
    NOT ISBLANK ( fact_orders[items] )
)

Revenue =
CALCULATE (
    SUM ( fact_order_items[price] ),
    fact_orders[in_window] = TRUE (),
    fact_orders[is_fulfilled] = TRUE ()
)

Freight = CALCULATE ( SUM ( fact_order_items[freight_value] ), fact_orders[in_window] = TRUE (), fact_orders[is_fulfilled] = TRUE () )
AOV = DIVIDE ( [Revenue], [Fulfilled Orders] )
Cancel or Unavailable Rate = 1 - DIVIDE ( [Fulfilled Orders], [Orders In Window] )

Delivered Orders =
CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[in_window] = TRUE (), fact_orders[delivery_measured] = TRUE () )

Late Orders = CALCULATE ( [Delivered Orders], fact_orders[is_late] = 1 )
Late Rate = DIVIDE ( [Late Orders], [Delivered Orders] )
Median Delivery Days = CALCULATE ( MEDIAN ( fact_orders[delivery_days] ), fact_orders[in_window] = TRUE (), fact_orders[delivery_measured] = TRUE () )
Avg Review = CALCULATE ( AVERAGE ( fact_orders[review_score] ), fact_orders[in_window] = TRUE () )
Low Review Share =
DIVIDE (
    CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[in_window] = TRUE (), fact_orders[review_score] <= 2 ),
    CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[in_window] = TRUE (), NOT ISBLANK ( fact_orders[review_score] ) )
)

Low Review Share (after delivery) =
CALCULATE ( [Low Review Share], fact_orders[review_before_delivery] = 0 )

Reviewed Before Delivery % =
DIVIDE (
    CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[review_before_delivery] = 1 ),
    CALCULATE ( COUNTROWS ( fact_orders ), NOT ISBLANK ( fact_orders[review_before_delivery] ) )
)

Revenue YoY % =
VAR cur = [Revenue]
VAR prev = CALCULATE ( [Revenue], SAMEPERIODLASTYEAR ( dim_date[date] ) )
RETURN DIVIDE ( cur - prev, prev )

// Delivery KPIs per seller / category: pass the item-table filter back to orders
Late Rate (by item filter) =
CALCULATE ( [Late Rate], CROSSFILTER ( fact_orders[order_id], fact_order_items[order_id], BOTH ) )
```

Calculated column for the review analysis (in `fact_orders`):
```DAX
Delivery Band =
SWITCH ( TRUE (),
    ISBLANK ( fact_orders[delivery_days] ), BLANK (),
    fact_orders[delivery_days] <= 7, "0-7",
    fact_orders[delivery_days] <= 14, "8-14",
    fact_orders[delivery_days] <= 21, "15-21",
    fact_orders[delivery_days] <= 30, "22-30",
    "31+" )
```

## 4. Pages

1. **Sales overview.** Cards: Revenue, Fulfilled Orders, AOV, Revenue YoY %. Column chart of Revenue by `dim_date[month]`. Bar chart of Revenue by `dim_product[category]` (top 10). Slicer: `dim_customer[region]`.
2. **Delivery.** Cards: Late Rate, Median Delivery Days. Line chart of median promised days and median actual days by month, with Late Rate as columns. Bar chart (or filled map) of Late Rate by `dim_customer[state]`. Matrix of Seller state × Customer state with Late Rate.
3. **Customer experience.** Two clustered column charts of Low Review Share by `Delivery Band`, with `is_late` as the legend: one with `Low Review Share (after delivery)`, one with all reviews. Card: Reviewed Before Delivery % for late orders (should show 74.5%).
4. **Seller scorecard.** Table of `dim_seller[seller_id]`, Revenue, Fulfilled Orders, Late Rate (by item filter), Avg Review. Conditional formatting: Late Rate > 15% red. Top N filter = 50 by Revenue.

## 5. Validate before publishing
The dashboard must show the same numbers as the Checks sheet in `output/Sales_Delivery_Performance.xlsx`:
- Fulfilled Orders = **97,905**
- Revenue = **R$ 13,449,529.68**
- Late Rate = **6.8%**
- RJ Late Rate = **12.1%**
- Low Review Share (after delivery), late orders, 8–14 day band = **14.3%**

If a number differs, check the `in_window` and `is_fulfilled` filters first.

## 6. Screenshots for the README
Export each page (**File → Export → PDF**, or screenshot at 1600 px width) to `docs/images/powerbi_*.png`. Add them to the README under a "Power BI dashboard" heading, and commit the `.pbix` to `powerbi/`.
