-- One row per customer type and month, with counts and dollars only, so any filter still adds up.
-- email_cost is sending and receiving. full_cost adds stored mail, support time and card fees.
WITH costed AS (
    SELECT
        u.month,
        a.customer_type,
        u.plan,
        i.amount,
        u.sent * c.sent_1000 / 1000 + u.gb_sent * c.gb_sent + u.received * c.received_1000 / 1000
            + u.gb_received * c.gb_received AS email_cost,
        u.gb_stored * c.gb_stored + u.support_minutes * c.support_minute
            + CASE WHEN i.amount > 0 THEN i.amount * c.card_share + c.card_fee ELSE 0 END AS other_cost
    FROM usage u
    JOIN accounts a ON a.account = u.account
    JOIN invoices i ON i.account = u.account AND i.month = u.month
    CROSS JOIN unit_costs c
)
SELECT
    month AS period,
    customer_type AS entity,
    COUNT(*) AS customers,
    SUM(amount) AS revenue,
    SUM(email_cost) AS email_cost,
    SUM(email_cost + other_cost) AS full_cost,
    SUM(amount - email_cost) AS email_profit,
    SUM(amount - email_cost - other_cost) AS full_profit,
    SUM(CASE WHEN plan <> 'Free' AND amount < email_cost THEN 1 ELSE 0 END) AS email_losing,
    SUM(CASE WHEN plan <> 'Free' AND amount < email_cost + other_cost THEN 1 ELSE 0 END) AS full_losing
FROM costed
GROUP BY month, customer_type
ORDER BY period, entity
