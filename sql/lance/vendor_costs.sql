-- Vendor cost as a share of what was billed that month, by vendor type.
WITH billed AS (
    SELECT month, SUM(billed) AS billed
    FROM invoices
    GROUP BY month
)
SELECT
    v.month AS period,
    v.vendor_type AS entity,
    SUM(v.cost) / NULLIF(MAX(b.billed), 0) AS value,
    SUM(v.cost) AS cost
FROM vendor_costs v
JOIN billed b ON b.month = v.month
GROUP BY v.month, v.vendor_type
ORDER BY period, entity
