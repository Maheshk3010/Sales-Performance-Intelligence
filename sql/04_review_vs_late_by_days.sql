-- Low-review share (1-2 stars) for late vs on-time orders, within the same delivery-time band.
-- review_timing separates reviews written after the order arrived from reviews written
-- while the customer was still waiting (74% of late orders' reviews).
WITH d AS (
    SELECT is_late,
           review_score,
           CASE WHEN review_before_delivery = 1 THEN 'before_delivery' ELSE 'after_delivery' END AS review_timing,
           CASE WHEN delivery_days <= 7  THEN '0-7'
                WHEN delivery_days <= 14 THEN '8-14'
                WHEN delivery_days <= 21 THEN '15-21'
                WHEN delivery_days <= 30 THEN '22-30'
                ELSE '31+' END AS delivery_band
    FROM fact_orders
    WHERE in_window = 1 AND delivery_measured = 1 AND review_score IS NOT NULL
)
SELECT delivery_band,
       is_late,
       COUNT(*)                                                              AS orders,
       ROUND(AVG(CASE WHEN review_score <= 2 THEN 1.0 ELSE 0 END), 4)        AS low_review_share,
       SUM(review_timing = 'after_delivery')                                AS orders_after_delivery,
       ROUND(AVG(CASE WHEN review_timing = 'after_delivery'
                      THEN (review_score <= 2) * 1.0 END), 4)               AS low_review_share_after_delivery
FROM d
GROUP BY delivery_band, is_late
ORDER BY delivery_band, is_late;
