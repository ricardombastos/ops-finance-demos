-- Net loss ratio by line, trailing 3 calendar months.
-- Net means after the share ceded to the group captive.
-- Lines with under 12 months of history are left out: a new book's ratio
-- climbs as claims develop and would raise false alarms.
WITH premium AS (
    SELECT
        month AS period,
        line,
        SUM(earned_premium * (1 - ceded_premium / NULLIF(written_premium, 0))) AS net_earned
    FROM policies
    GROUP BY month, line
),
losses AS (
    SELECT
        calendar_month AS period,
        line,
        SUM(incurred - ceded_incurred) AS net_incurred
    FROM claims
    GROUP BY calendar_month, line
),
joined AS (
    SELECT
        p.period,
        p.line,
        p.net_earned,
        COALESCE(l.net_incurred, 0) AS net_incurred,
        ROW_NUMBER() OVER (PARTITION BY p.line ORDER BY p.period) AS months_of_history
    FROM premium p
    LEFT JOIN losses l ON l.period = p.period AND l.line = p.line
),
rolling AS (
    SELECT
        period,
        line,
        months_of_history,
        SUM(net_incurred) OVER (PARTITION BY line ORDER BY period ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS incurred_3m,
        SUM(net_earned) OVER (PARTITION BY line ORDER BY period ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS earned_3m
    FROM joined
)
SELECT
    period,
    line AS entity,
    incurred_3m / NULLIF(earned_3m, 0) AS value,
    incurred_3m,
    earned_3m
FROM rolling
WHERE months_of_history >= 12
ORDER BY period, entity
