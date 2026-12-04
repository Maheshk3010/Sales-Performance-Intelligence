-- Star schema for the Olist warehouse (SQLite syntax; standard SQL apart from types).
PRAGMA foreign_keys = ON;
DROP TABLE IF EXISTS fact_order_items;
DROP TABLE IF EXISTS fact_orders;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_seller;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_date;

CREATE TABLE dim_date (
    date        TEXT PRIMARY KEY,      -- YYYY-MM-DD
    year        INTEGER NOT NULL,
    month_num   INTEGER NOT NULL,
    month       TEXT    NOT NULL,      -- YYYY-MM
    month_name  TEXT    NOT NULL,
    quarter     TEXT    NOT NULL,
    weekday     TEXT    NOT NULL,
    is_weekend  INTEGER NOT NULL
);

CREATE TABLE dim_customer (
    customer_id         TEXT PRIMARY KEY,   -- one per order in Olist
    customer_unique_id  TEXT NOT NULL,      -- the real person
    zip_prefix          TEXT,
    city                TEXT,
    state               TEXT NOT NULL,
    region              TEXT NOT NULL
);

CREATE TABLE dim_seller (
    seller_id   TEXT PRIMARY KEY,
    zip_prefix  TEXT,
    city        TEXT,
    state       TEXT NOT NULL,
    region      TEXT NOT NULL
);

CREATE TABLE dim_product (
    product_id  TEXT PRIMARY KEY,
    category    TEXT NOT NULL,          -- English name, 'unknown' when missing
    weight_g    REAL,
    photos      REAL
);

CREATE TABLE fact_orders (
    order_id            TEXT PRIMARY KEY,
    customer_id         TEXT NOT NULL REFERENCES dim_customer (customer_id),
    customer_unique_id  TEXT NOT NULL,
    order_status        TEXT NOT NULL,
    is_fulfilled        INTEGER NOT NULL,   -- 0 for canceled / unavailable
    in_window           INTEGER NOT NULL,   -- purchased Jan 2017 - Aug 2018
    purchase_date       TEXT NOT NULL REFERENCES dim_date (date),
    month               TEXT NOT NULL,
    purchase_ts         TEXT NOT NULL,
    delivered_ts        TEXT,
    estimated_date      TEXT,
    items               REAL,
    items_value         REAL,
    freight_value       REAL,
    payment_value       REAL,
    installments        REAL,
    main_payment_type   TEXT,
    delivery_measured   INTEGER NOT NULL,
    delivery_days       REAL,
    promised_days       REAL,
    is_late             REAL,               -- 1/0, NULL when not delivered
    days_late           REAL,
    review_score            REAL,
    review_before_delivery  REAL,           -- 1 if the review was written before the order arrived
    date_flag               TEXT
);

CREATE TABLE fact_order_items (
    order_id       TEXT    NOT NULL REFERENCES fact_orders (order_id),
    order_item_id  INTEGER NOT NULL,
    product_id     TEXT    NOT NULL REFERENCES dim_product (product_id),
    seller_id      TEXT    NOT NULL REFERENCES dim_seller (seller_id),
    customer_id    TEXT    NOT NULL,
    purchase_date  TEXT    NOT NULL,
    price          REAL    NOT NULL,
    freight_value  REAL    NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
);
CREATE INDEX ix_items_seller  ON fact_order_items (seller_id);
CREATE INDEX ix_items_product ON fact_order_items (product_id);
CREATE INDEX ix_orders_month  ON fact_orders (month);
