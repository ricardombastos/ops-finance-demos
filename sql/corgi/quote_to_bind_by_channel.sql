-- Share of quotes that become bound policies, by channel.
SELECT
    month AS period,
    channel AS entity,
    SUM(binds) * 1.0 / NULLIF(SUM(quotes), 0) AS value,
    SUM(quotes) AS quotes,
    SUM(binds) AS binds
FROM quotes
GROUP BY month, channel
ORDER BY period, entity
