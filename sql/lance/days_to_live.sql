-- Average days from signing to live, by phone system, for hotels that went live in the last 3 months.
WITH months AS (
    SELECT DISTINCT month FROM invoices
),
went_live AS (
    SELECT
        DATE_TRUNC('month', live_date) AS live_month,
        phone_system,
        COUNT(*) AS hotels,
        SUM(DATEDIFF('day', signed_date, live_date)) AS days
    FROM hotels
    WHERE live_date IS NOT NULL
    GROUP BY DATE_TRUNC('month', live_date), phone_system
),
grid AS (
    SELECT m.month, p.phone_system
    FROM months m
    CROSS JOIN (SELECT DISTINCT phone_system FROM hotels) p
),
rolling AS (
    SELECT
        g.month AS period,
        g.phone_system AS entity,
        SUM(COALESCE(w.days, 0)) OVER (PARTITION BY g.phone_system ORDER BY g.month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS days_3m,
        SUM(COALESCE(w.hotels, 0)) OVER (PARTITION BY g.phone_system ORDER BY g.month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS hotels_3m
    FROM grid g
    LEFT JOIN went_live w ON w.live_month = DATE_TRUNC('month', g.month) AND w.phone_system = g.phone_system
)
SELECT
    period,
    entity,
    days_3m * 1.0 / hotels_3m AS value,
    hotels_3m
FROM rolling
WHERE hotels_3m > 0
ORDER BY period, entity
