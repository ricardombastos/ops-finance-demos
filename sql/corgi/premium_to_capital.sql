-- Net written premium over the trailing 12 months, divided by each carrier's capital.
WITH monthly AS (
    SELECT month AS period, entity_id, SUM(written_premium - ceded_premium) AS net_written
    FROM policies
    GROUP BY month, entity_id
),
rolling AS (
    SELECT
        period,
        entity_id,
        SUM(net_written) OVER (PARTITION BY entity_id ORDER BY period ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) AS net_written_12m
    FROM monthly
)
SELECT
    r.period,
    e.name AS entity,
    r.net_written_12m / NULLIF(e.capital_usd, 0) AS value,
    r.net_written_12m,
    e.capital_usd
FROM rolling r
JOIN entities e ON e.entity_id = r.entity_id
WHERE e.capital_usd > 0
ORDER BY r.period, entity
