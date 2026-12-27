-- Invoices the app marks as paid, less what the bank received for them, by buyer, at month end.
WITH months AS (SELECT DISTINCT month FROM budget),
buyers AS (SELECT DISTINCT buyer FROM sales),
gaps AS (
    SELECT
        months.month,
        invoices.buyer,
        invoices.invoice_id,
        MAX(invoices.amount) AS marked_paid,
        COALESCE(SUM(bank.amount), 0) AS in_bank
    FROM months
    JOIN invoices ON invoices.app_paid_date <= months.month
    LEFT JOIN bank ON bank.invoice_id = invoices.invoice_id AND bank.received_date <= months.month
    GROUP BY months.month, invoices.buyer, invoices.invoice_id
)
SELECT
    months.month AS period,
    buyers.buyer AS entity,
    COALESCE(SUM(GREATEST(gaps.marked_paid - gaps.in_bank, 0)), 0) AS value,
    COALESCE(SUM(gaps.marked_paid), 0) AS marked_paid,
    COALESCE(SUM(gaps.in_bank), 0) AS in_bank
FROM months
CROSS JOIN buyers
LEFT JOIN gaps ON gaps.month = months.month AND gaps.buyer = buyers.buyer
GROUP BY months.month, buyers.buyer
ORDER BY period, entity
