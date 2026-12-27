-- One row per channel and month, with counts and dollars only, so any filter still adds up.
-- Rates are worked out after adding. "reported" keeps payments that arrived twice; "revenue" counts each once.
WITH payments AS (
    SELECT payment_id, month, channel, MAX(amount) AS amount, COUNT(*) AS times
    FROM payment_events
    GROUP BY payment_id, month, channel
),
money AS (
    SELECT month, channel, SUM(amount) AS revenue, SUM(amount * times) AS reported, SUM(times) AS reported_paid
    FROM payments
    GROUP BY month, channel
),
steps AS (
    SELECT month, channel, SUM(visits) AS visits, SUM(signups) AS signups, SUM(paid) AS paid
    FROM visits
    GROUP BY month, channel
)
SELECT
    a.month AS period,
    a.channel AS entity,
    a.spend,
    a.views,
    a.clicks,
    s.visits,
    s.signups,
    s.paid,
    COALESCE(m.reported_paid, 0) AS reported_paid,
    COALESCE(m.revenue, 0) AS revenue,
    COALESCE(m.reported, 0) AS reported
FROM ads a
JOIN steps s ON s.month = a.month AND s.channel = a.channel
LEFT JOIN money m ON m.month = a.month AND m.channel = a.channel
ORDER BY period, entity
