-- First-payment revenue per ad dollar, by channel and month. Each payment counts once, however many times it was sent.
WITH payments AS (
    SELECT payment_id, month, channel, MAX(amount) AS amount
    FROM payment_events
    GROUP BY payment_id, month, channel
),
revenue AS (
    SELECT month, channel, SUM(amount) AS revenue, SUM(amount * amount) AS squares, COUNT(*) AS payments
    FROM payments
    GROUP BY month, channel
),
reported AS (
    SELECT month, channel, SUM(amount) AS reported_revenue
    FROM payment_events
    GROUP BY month, channel
)
SELECT
    a.month AS period,
    a.channel AS entity,
    COALESCE(r.revenue, 0) * 1.0 / NULLIF(a.spend, 0) AS value,
    COALESCE(e.reported_revenue, 0) * 1.0 / NULLIF(a.spend, 0) AS reported,
    a.spend,
    r.revenue,
    r.squares,
    r.payments
FROM ads a
LEFT JOIN revenue r ON r.month = a.month AND r.channel = a.channel
LEFT JOIN reported e ON e.month = a.month AND e.channel = a.channel
ORDER BY period, entity
