-- Orders with a payment but no items (never fulfilled) - candidates for refund checks
SELECT o.order_status,
       COUNT(*)                         AS orders,
       ROUND(SUM(o.payment_value), 2)   AS paid_brl
FROM fact_orders o
WHERE o.payment_value IS NOT NULL AND o.items IS NULL
GROUP BY o.order_status
ORDER BY orders DESC;
