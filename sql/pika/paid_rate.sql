-- Share of sign-ups that make a first payment, by channel and month.
SELECT
    month AS period,
    channel AS entity,
    SUM(paid) * 1.0 / NULLIF(SUM(signups), 0) AS value,
    SUM(paid) AS paid,
    SUM(signups) AS signups
FROM visits
GROUP BY month, channel
ORDER BY period, entity
