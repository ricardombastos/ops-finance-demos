-- Invoices the app marks as paid, less what the bank received for them, by buyer, at month end.
-- A bank line belongs to the invoice its reference names. With no reference, it belongs to an invoice from the same
-- payer for the same amount, if there is exactly one and no other line names it. Anything else backs nothing.
WITH unnamed AS (
    SELECT invoices.*
    FROM invoices
    LEFT JOIN bank ON bank.reference = invoices.invoice_id
    WHERE bank.receipt_id IS NULL
),
matched AS (
    SELECT bank.receipt_id, bank.received_date, bank.amount, invoices.invoice_id
    FROM bank
    JOIN invoices ON invoices.invoice_id = bank.reference
    UNION ALL
    SELECT bank.receipt_id, bank.received_date, bank.amount, MAX(unnamed.invoice_id) AS invoice_id
    FROM bank
    JOIN unnamed
        ON unnamed.buyer = bank.payer
        AND unnamed.amount = bank.amount
        AND unnamed.issued_date <= bank.received_date
    WHERE bank.reference IS NULL
    GROUP BY bank.receipt_id, bank.received_date, bank.amount
    HAVING COUNT(*) = 1
),
months AS (SELECT DISTINCT month FROM budget),
buyers AS (SELECT DISTINCT buyer FROM sales),
gaps AS (
    SELECT
        months.month,
        invoices.buyer,
        invoices.invoice_id,
        MAX(invoices.amount) AS marked_paid,
        COALESCE(SUM(matched.amount), 0) AS in_bank
    FROM months
    JOIN invoices ON invoices.app_paid_date <= months.month
    LEFT JOIN matched ON matched.invoice_id = invoices.invoice_id AND matched.received_date <= months.month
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
