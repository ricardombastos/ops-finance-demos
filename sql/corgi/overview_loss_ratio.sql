-- Whole-portfolio net loss ratio, trailing 3 calendar months.
WITH premium AS (
    SELECT month AS period, SUM(earned_premium * (1 - ceded_premium / NULLIF(written_premium, 0))) AS net_earned
    FROM policies
    GROUP BY month
),
losses AS (
    SELECT calendar_month AS period, SUM(incurred - ceded_incurred) AS net_incurred
    FROM claims
    GROUP BY calendar_month
)
SELECT
    p.period,
    SUM(COALESCE(l.net_incurred, 0)) OVER (ORDER BY p.period ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)
        / NULLIF(SUM(p.net_earned) OVER (ORDER BY p.period ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0) AS value
FROM premium p
LEFT JOIN losses l ON l.period = p.period
ORDER BY p.period
