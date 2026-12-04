# Data dictionary

## Source tables (data/raw, from the Olist dataset)
| File | Rows | Contents |
|---|---:|---|
| olist_orders_dataset | 99,441 | order status and timestamps (purchase, approval, carrier, delivery, estimated delivery) |
| olist_order_items_dataset | 112,650 | one row per item: product, seller, price, freight |
| olist_order_payments_dataset | 103,886 | payment type, instalments, value (several rows per order possible) |
| olist_order_reviews_dataset | 99,224 | review score 1–5 and comments |
| olist_customers_dataset | 99,441 | customer_id (one per order), customer_unique_id (the person), city, state |
| olist_sellers_dataset | 3,095 | seller city and state |
| olist_products_dataset | 32,951 | category (Portuguese), size, weight |
| product_category_name_translation | 71 | Portuguese → English category names |

## Star schema (output/model, rebuilt by src/etl.py)
**fact_orders** (one row per order)
| Column | Description |
|---|---|
| order_id, customer_id, customer_unique_id | keys |
| order_status | delivered, shipped, canceled, unavailable, invoiced, processing, created, approved |
| is_fulfilled | status not canceled / unavailable |
| in_window | purchased Jan 2017 – Aug 2018 |
| purchase_date, month, purchase_ts | purchase date (date table key), YYYY-MM, timestamp |
| delivered_ts, estimated_date | customer delivery timestamp, estimated delivery date |
| items, items_value, freight_value | item count, sum of item prices, sum of freight |
| payment_value, installments, main_payment_type | total paid, max instalments, payment type with the largest value |
| delivery_measured | delivered with a delivery date |
| delivery_days, promised_days | actual and promised delivery time in days |
| is_late, days_late | 1/0 delivered after the estimated date; days after it |
| review_score | 1–5 (latest review) |
| review_before_delivery | 1 if the review was written before the order arrived, 0 if after; blank if not delivered |
| date_flag | carrier_before_purchase / delivered_before_carrier |

**fact_order_items** (one row per item): order_id, order_item_id, product_id, seller_id, customer_id, purchase_date, price, freight_value

**dim_customer**: customer_id, customer_unique_id, zip_prefix, city, state, region · **dim_seller**: seller_id, zip_prefix, city, state, region · **dim_product**: product_id, category (English; "unknown" if missing), weight_g, photos · **dim_date**: date, year, month_num, month, month_name, quarter, weekday, is_weekend

Regions follow the IBGE macro-regions: North, Northeast, Center-West, Southeast, South.
