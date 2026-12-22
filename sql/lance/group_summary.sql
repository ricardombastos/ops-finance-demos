-- One row per hotel group for the latest month.
WITH latest AS (
    SELECT MAX(month) AS month FROM invoices
),
counts AS (
    SELECT
        h.hotel_group,
        SUM(CASE WHEN h.live_date <= l.month THEN 1 ELSE 0 END) AS live,
        SUM(CASE WHEN h.live_date IS NULL OR h.live_date > l.month THEN 1 ELSE 0 END) AS waiting
    FROM hotels h
    CROSS JOIN latest l
    GROUP BY h.hotel_group
)
SELECT
    c.hotel_group,
    c.live,
    c.waiting,
    i.billed,
    k.resolved * 1.0 / NULLIF(k.answered, 0) AS resolved_share,
    i.unpaid_over_30_days / NULLIF(i.unpaid, 0) AS late_share
FROM counts c
CROSS JOIN latest l
LEFT JOIN invoices i ON i.hotel_group = c.hotel_group AND i.month = l.month
LEFT JOIN calls k ON k.hotel_group = c.hotel_group AND k.month = l.month
ORDER BY i.billed DESC
