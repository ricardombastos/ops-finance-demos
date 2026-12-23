-- The four steps behind the cost of one paying user, by channel and month.
-- cost per paying user = price of 1,000 views / 1,000 / (clicks per view * sign-ups per visit * payers per sign-up)
WITH steps AS (
    SELECT month, channel, SUM(visits) AS visits, SUM(signups) AS signups, SUM(paid) AS paid
    FROM visits
    GROUP BY month, channel
)
SELECT
    a.month AS period,
    a.channel AS entity,
    a.spend * 1000.0 / NULLIF(a.views, 0) AS view_price,
    a.clicks * 1000.0 / NULLIF(a.views, 0) AS click_rate,
    s.signups * 1.0 / NULLIF(s.visits, 0) AS signup_rate,
    s.paid * 1.0 / NULLIF(s.signups, 0) AS paid_rate,
    a.spend * 1.0 / NULLIF(s.paid, 0) AS cost_per_payer
FROM ads a
JOIN steps s ON s.month = a.month AND s.channel = a.channel
ORDER BY period, entity
