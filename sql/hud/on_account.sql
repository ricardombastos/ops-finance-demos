-- What each buyer owes on its monthly account at month end: purchases not billed yet, plus statements not paid yet.
WITH months AS (SELECT DISTINCT month FROM budget),
buyers AS (SELECT DISTINCT buyer FROM sales),
account AS (
    SELECT sales.buyer, sales.sold_date, sales.amount, invoices.app_paid_date
    FROM sales
    LEFT JOIN invoices ON invoices.invoice_id = sales.invoice_id
    WHERE sales.billing = 'account'
)
SELECT
    months.month AS period,
    buyers.buyer AS entity,
    COALESCE(SUM(account.amount), 0) AS value
FROM months
CROSS JOIN buyers
LEFT JOIN account
    ON account.buyer = buyers.buyer
    AND account.sold_date <= months.month
    AND (account.app_paid_date IS NULL OR account.app_paid_date > months.month)
GROUP BY months.month, buyers.buyer
ORDER BY period, entity
