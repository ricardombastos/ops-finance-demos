-- Days the oldest unpaid account statement is past due, by buyer, at month end.
-- Single purchases are left out: nothing is delivered until they are paid.
WITH months AS (SELECT DISTINCT month FROM budget),
buyers AS (SELECT DISTINCT buyer FROM sales)
SELECT
    months.month AS period,
    buyers.buyer AS entity,
    COALESCE(MAX(DATEDIFF('day', invoices.due_date, months.month)), 0) AS value,
    COALESCE(SUM(invoices.amount), 0) AS overdue
FROM months
CROSS JOIN buyers
LEFT JOIN invoices
    ON invoices.buyer = buyers.buyer
    AND invoices.billing = 'account'
    AND invoices.due_date < months.month
    AND (invoices.app_paid_date IS NULL OR invoices.app_paid_date > months.month)
GROUP BY months.month, buyers.buyer
ORDER BY period, entity
