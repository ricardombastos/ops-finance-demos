-- What an offer has cost for every customer who is still active: points owed, minus the fee on the same dollars.
WITH months AS (SELECT DISTINCT month FROM activity),
owed AS (
    SELECT
        customers.customer_id,
        customers.offer,
        customers.check_date,
        customers.fee_usd,
        ROUND(LEAST(offers.points + offers.points_per_usd * FLOOR(customers.held_usd), offers.most_points) * offers.usd_per_1000_points / 1000, 2) AS points_usd
    FROM customers
    JOIN offers ON offers.offer = customers.offer
    WHERE customers.held_usd >= 100
)
SELECT
    months.month AS period,
    owed.offer AS entity,
    SUM(owed.points_usd - owed.fee_usd) / NULLIF(COUNT(activity.customer_id), 0) AS value,
    COUNT(activity.customer_id) AS still_active,
    COUNT(*) AS people
FROM months
JOIN owed ON owed.check_date <= months.month
LEFT JOIN activity ON activity.month = months.month AND activity.customer_id = owed.customer_id
GROUP BY months.month, owed.offer
ORDER BY period, entity
