-- Points the partner has billed so far that the offer's own rules do not owe, in dollars.
-- Owed: at least $100 still held at the check, and one line per person, for their own offer.
WITH months AS (SELECT DISTINCT month FROM activity),
owed AS (
    SELECT
        customers.customer_id,
        customers.offer,
        ROUND(LEAST(offers.points + offers.points_per_usd * FLOOR(customers.held_usd), offers.most_points) * offers.usd_per_1000_points / 1000, 2) AS points_usd
    FROM customers
    JOIN offers ON offers.offer = customers.offer
    WHERE customers.held_usd >= 100
),
lines AS (
    SELECT
        bill.offer,
        bill.credited_date,
        bill.amount_usd,
        CASE WHEN ROW_NUMBER() OVER (PARTITION BY bill.customer_id, bill.offer ORDER BY bill.line_id) = 1 THEN COALESCE(owed.points_usd, 0) ELSE 0 END AS due_usd
    FROM bill
    LEFT JOIN owed ON owed.customer_id = bill.customer_id AND owed.offer = bill.offer
)
SELECT
    months.month AS period,
    lines.offer AS entity,
    SUM(lines.amount_usd - lines.due_usd) AS value,
    SUM(CASE WHEN lines.due_usd < lines.amount_usd THEN 1 ELSE 0 END) AS lines_not_owed,
    SUM(lines.amount_usd) AS billed_usd
FROM months
JOIN lines ON lines.credited_date <= months.month
GROUP BY months.month, lines.offer
ORDER BY period, entity
