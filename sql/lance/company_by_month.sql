-- The company in one row a month: hotels live and waiting at month end, and what was billed.
WITH billed AS (
    SELECT month, SUM(billed) AS billed
    FROM invoices
    GROUP BY month
)
SELECT
    b.month AS period,
    SUM(CASE WHEN h.live_date <= b.month THEN 1 ELSE 0 END) AS live,
    SUM(CASE WHEN h.live_date IS NULL OR h.live_date > b.month THEN 1 ELSE 0 END) AS waiting,
    MAX(b.billed) AS billed
FROM billed b
JOIN hotels h ON h.signed_date <= b.month
GROUP BY b.month
ORDER BY period
