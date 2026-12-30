-- Work delivered in the month that is on no invoice, by customer.
SELECT
    month AS period,
    customer AS entity,
    SUM(CASE WHEN invoice_id IS NULL THEN amount ELSE 0 END) AS value,
    SUM(amount) AS delivered
FROM work
GROUP BY month, customer
ORDER BY period, entity
