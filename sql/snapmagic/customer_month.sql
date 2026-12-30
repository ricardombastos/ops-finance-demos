-- One row per customer and month end, in dollars only, so any filter still adds up.
WITH months AS (SELECT DISTINCT month FROM work),
delivered AS (
    SELECT month, customer, SUM(amount) AS delivered, SUM(CASE WHEN invoice_id IS NULL THEN amount ELSE 0 END) AS not_billed
    FROM work
    GROUP BY month, customer
),
owed AS (
    SELECT
        months.month,
        invoices.customer,
        invoices.due_date,
        invoices.amount - CASE WHEN invoices.paid_date <= months.month THEN invoices.paid_amount ELSE 0 END AS still_open
    FROM months
    JOIN invoices ON invoices.issued_date <= months.month
),
totals AS (
    SELECT
        month,
        customer,
        SUM(still_open) AS still_open,
        SUM(CASE WHEN due_date < month THEN still_open ELSE 0 END) AS overdue
    FROM owed
    GROUP BY month, customer
)
SELECT
    delivered.month AS period,
    delivered.customer AS entity,
    delivered.delivered,
    delivered.not_billed,
    COALESCE(totals.still_open, 0) AS still_open,
    COALESCE(totals.overdue, 0) AS overdue
FROM delivered
LEFT JOIN totals ON totals.month = delivered.month AND totals.customer = delivered.customer
ORDER BY period, entity
