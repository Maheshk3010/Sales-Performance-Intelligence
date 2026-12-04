-- Delivery performance by customer state (delivered orders with a delivery date)
SELECT c.state,
       c.region,
       COUNT(*)                          AS delivered,
       ROUND(AVG(o.is_late), 4)          AS late_rate,
       ROUND(AVG(o.review_score), 4)     AS avg_review
FROM fact_orders o
JOIN dim_customer c USING (customer_id)
WHERE o.in_window = 1 AND o.delivery_measured = 1
GROUP BY c.state, c.region
ORDER BY delivered DESC;
