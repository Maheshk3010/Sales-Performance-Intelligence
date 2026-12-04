-- Monthly sales KPIs (fulfilled orders, Jan 2017 - Aug 2018)
WITH ful AS (
    SELECT order_id, month, customer_unique_id
    FROM fact_orders
    WHERE in_window = 1 AND is_fulfilled = 1 AND items IS NOT NULL   -- 5 fulfilled-status orders have no items
),
all_orders AS (
    SELECT month, COUNT(*) AS n FROM fact_orders WHERE in_window = 1 GROUP BY month
)
SELECT f.month,
       COUNT(DISTINCT f.order_id)                                   AS orders,
       COUNT(DISTINCT f.customer_unique_id)                         AS customers,
       COUNT(*)                                                     AS items,
       ROUND(SUM(i.price), 2)                                       AS revenue,
       ROUND(SUM(i.freight_value), 2)                               AS freight,
       ROUND(SUM(i.price) / COUNT(DISTINCT f.order_id), 2)          AS aov,
       ROUND(1 - 1.0 * COUNT(DISTINCT f.order_id) / a.n, 4)         AS cancel_or_unavailable_rate
FROM ful f
JOIN fact_order_items i USING (order_id)
JOIN all_orders a USING (month)
GROUP BY f.month
ORDER BY f.month;
