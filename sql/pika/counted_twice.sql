-- Share of payments that reached the reports more than once, by channel and month.
WITH sent AS (
    SELECT payment_id, month, channel, COUNT(*) AS times
    FROM payment_events
    GROUP BY payment_id, month, channel
)
SELECT
    month AS period,
    channel AS entity,
    SUM(CASE WHEN times > 1 THEN 1 ELSE 0 END) * 1.0 / COUNT(*) AS value,
    SUM(CASE WHEN times > 1 THEN 1 ELSE 0 END) AS counted_twice,
    COUNT(*) AS payments
FROM sent
GROUP BY month, channel
ORDER BY period, entity
