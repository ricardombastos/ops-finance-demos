-- Days the oldest open invoice is past due, by customer, at month end.
WITH months AS (SELECT DISTINCT month FROM work),
customers AS (SELECT DISTINCT customer FROM work)
SELECT
    months.month AS period,
    customers.customer AS entity,
    COALESCE(MAX(DATEDIFF('day', invoices.due_date, months.month)), 0) AS value,
    COUNT(invoices.invoice_id) AS invoices_late
FROM months
CROSS JOIN customers
LEFT JOIN invoices
    ON invoices.customer = customers.customer
    AND invoices.due_date < months.month
    AND (invoices.paid_date IS NULL OR invoices.paid_date > months.month OR invoices.paid_amount < invoices.amount)
GROUP BY months.month, customers.customer
ORDER BY period, entity
