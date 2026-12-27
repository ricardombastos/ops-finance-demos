-- Share of Startup customers whose use would cost less on Developer with add-ons, at the prices of that month.
-- Developer stops at 10 GB of storage and has no SOC 2 report, so customers who need more than that do not count.
WITH compared AS (
    SELECT
        u.month,
        a.customer_type,
        i.amount AS bill,
        p.base
            + GREATEST(u.inboxes - p.inboxes, 0) * p.extra_inbox
            + GREATEST(u.domains - p.domains, 0) * p.extra_domain
            + CEIL(GREATEST(u.sent - p.sends, 0) / 1000.0) * p.extra_sends_1000
            + GREATEST(u.seats - p.seats, 0) * p.extra_seat AS developer_bill,
        CASE WHEN a.needs_soc2 = 0 AND u.gb_stored <= p.gb_stored THEN 1 ELSE 0 END AS fits
    FROM usage u
    JOIN accounts a ON a.account = u.account
    JOIN invoices i ON i.account = u.account AND i.month = u.month
    JOIN developer_prices p ON p.month = u.month
    WHERE u.plan = 'Startup'
)
SELECT
    month AS period,
    customer_type AS entity,
    SUM(CASE WHEN fits = 1 AND developer_bill < bill THEN 1 ELSE 0 END) * 1.0 / COUNT(*) AS value,
    SUM(CASE WHEN fits = 1 AND developer_bill < bill THEN 1 ELSE 0 END) AS cheaper,
    SUM(CASE WHEN fits = 1 AND developer_bill < bill THEN bill - developer_bill ELSE 0 END) AS saving
FROM compared
GROUP BY month, customer_type
ORDER BY period, entity
