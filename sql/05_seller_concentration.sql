-- Seller revenue ranking and cumulative share (window function)
WITH s AS (
    SELECT i.seller_id, SUM(i.price) AS revenue
    FROM fact_order_items i
    JOIN fact_orders o USING (order_id)
    WHERE o.in_window = 1 AND o.is_fulfilled = 1
    GROUP BY i.seller_id
)
SELECT seller_id,
       ROUND(revenue, 2)                                                        AS revenue,
       RANK() OVER (ORDER BY revenue DESC)                                      AS revenue_rank,
       ROUND(SUM(revenue) OVER (ORDER BY revenue DESC
                                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
             / SUM(revenue) OVER (), 4)                                         AS cum_revenue_share
FROM s
ORDER BY revenue DESC;
