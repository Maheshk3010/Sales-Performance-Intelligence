-- Revenue by product category (fulfilled orders in the window)
SELECT p.category,
       ROUND(SUM(i.price), 2)                      AS revenue,
       COUNT(*)                                    AS items,
       COUNT(DISTINCT i.order_id)                  AS orders,
       ROUND(SUM(i.price) / (SELECT SUM(i2.price)
                             FROM fact_order_items i2
                             JOIN fact_orders o2 USING (order_id)
                             WHERE o2.in_window = 1 AND o2.is_fulfilled = 1), 4) AS revenue_share
FROM fact_order_items i
JOIN fact_orders o USING (order_id)
JOIN dim_product p USING (product_id)
WHERE o.in_window = 1 AND o.is_fulfilled = 1
GROUP BY p.category
ORDER BY revenue DESC;
