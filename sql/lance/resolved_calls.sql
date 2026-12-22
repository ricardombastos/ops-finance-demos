-- Share of guest calls the agent resolves without hotel staff, by hotel group and month.
SELECT
    month AS period,
    hotel_group AS entity,
    SUM(resolved) * 1.0 / NULLIF(SUM(answered), 0) AS value,
    SUM(answered) AS answered,
    SUM(resolved) AS resolved
FROM calls
GROUP BY month, hotel_group
ORDER BY period, entity
