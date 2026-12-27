-- Gross margin by type of paying customer: what is left of each dollar after email, storage, support and card fees.
SELECT
    u.month AS period,
    a.customer_type AS entity,
    1 - SUM(u.sent * c.sent_1000 / 1000 + u.gb_sent * c.gb_sent + u.received * c.received_1000 / 1000
        + u.gb_received * c.gb_received + u.gb_stored * c.gb_stored + u.support_minutes * c.support_minute
        + i.amount * c.card_share + c.card_fee) / SUM(i.amount) AS value,
    SUM(i.amount) AS revenue,
    SUM(u.gb_stored) AS gb_stored
FROM usage u
JOIN accounts a ON a.account = u.account
JOIN invoices i ON i.account = u.account AND i.month = u.month
CROSS JOIN unit_costs c
WHERE i.amount > 0
GROUP BY u.month, a.customer_type
ORDER BY period, entity
