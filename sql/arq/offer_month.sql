-- One row per offer and month end, in people and dollars only, so any filter still adds up.
-- Owed: at least $100 still held at the check, and one line per person, for their own offer.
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
),
kept AS (
    SELECT
        months.month,
        owed.offer,
        COUNT(*) AS people,
        COUNT(activity.customer_id) AS active,
        SUM(owed.points_usd - owed.fee_usd) AS net_cost_usd
    FROM months
    JOIN owed ON owed.check_date <= months.month
    LEFT JOIN activity ON activity.month = months.month AND activity.customer_id = owed.customer_id
    GROUP BY months.month, owed.offer
),
lines AS (
    SELECT
        bill.offer,
        bill.credited_date,
        bill.amount_usd,
        CASE WHEN ROW_NUMBER() OVER (PARTITION BY bill.customer_id, bill.offer ORDER BY bill.line_id) = 1 THEN COALESCE(owed.points_usd, 0) ELSE 0 END AS due_usd
    FROM bill
    LEFT JOIN owed ON owed.customer_id = bill.customer_id AND owed.offer = bill.offer
),
billed AS (
    SELECT months.month, lines.offer, SUM(lines.amount_usd) AS billed_usd, SUM(lines.amount_usd - lines.due_usd) AS not_owed_usd
    FROM months
    JOIN lines ON lines.credited_date <= months.month
    GROUP BY months.month, lines.offer
)
SELECT
    kept.month AS period,
    kept.offer AS entity,
    kept.people,
    kept.active,
    kept.net_cost_usd,
    COALESCE(billed.billed_usd, 0) AS billed_usd,
    COALESCE(billed.not_owed_usd, 0) AS not_owed_usd
FROM kept
LEFT JOIN billed ON billed.month = kept.month AND billed.offer = kept.offer
ORDER BY period, entity
