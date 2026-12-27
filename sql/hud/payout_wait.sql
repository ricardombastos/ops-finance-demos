-- Days the oldest open payout request has waited, by seller, at month end.
WITH months AS (SELECT DISTINCT month FROM budget),
sellers AS (SELECT DISTINCT seller FROM sales)
SELECT
    months.month AS period,
    sellers.seller AS entity,
    COALESCE(MAX(DATEDIFF('day', payouts.requested_date, months.month)), 0) AS value,
    COALESCE(SUM(payouts.earnings), 0) AS earnings_waiting
FROM months
CROSS JOIN sellers
LEFT JOIN payouts
    ON payouts.seller = sellers.seller
    AND payouts.requested_date <= months.month
    AND (payouts.released_date IS NULL OR payouts.released_date > months.month)
GROUP BY months.month, sellers.seller
ORDER BY period, entity
