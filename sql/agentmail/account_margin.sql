-- Gross margin on the eight paying customers that cost the most to serve in the latest month.
WITH costed AS (
    SELECT
        u.month,
        u.account,
        i.amount,
        u.gb_stored,
        u.sent * c.sent_1000 / 1000 + u.gb_sent * c.gb_sent + u.received * c.received_1000 / 1000
            + u.gb_received * c.gb_received + u.gb_stored * c.gb_stored + u.support_minutes * c.support_minute
            + i.amount * c.card_share + c.card_fee AS cost
    FROM usage u
    JOIN invoices i ON i.account = u.account AND i.month = u.month
    CROSS JOIN unit_costs c
    WHERE i.amount > 0
),
ranked AS (
    SELECT account, month, ROW_NUMBER() OVER (PARTITION BY month ORDER BY cost DESC, account) AS place
    FROM costed
),
largest AS (
    SELECT account
    FROM ranked
    WHERE place <= 8 AND month = (SELECT MAX(month) FROM usage)
)
SELECT
    d.month AS period,
    d.account AS entity,
    1 - d.cost / d.amount AS value,
    d.amount,
    d.cost,
    d.gb_stored
FROM costed d
JOIN largest l ON l.account = d.account
ORDER BY period, entity
