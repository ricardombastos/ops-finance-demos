-- Share of unpaid invoices that are more than 30 days late, by hotel group, at month end.
SELECT
    month AS period,
    hotel_group AS entity,
    SUM(unpaid_over_30_days) / NULLIF(SUM(unpaid), 0) AS value,
    SUM(unpaid_over_30_days) AS unpaid_over_30_days,
    SUM(unpaid) AS unpaid
FROM invoices
GROUP BY month, hotel_group
ORDER BY period, entity
