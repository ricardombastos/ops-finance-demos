-- Of the people owed points whose 30 days are over, the share who had them within 30 days of the check.
WITH months AS (SELECT DISTINCT month FROM activity),
credited AS (
    SELECT customer_id, offer, MIN(credited_date) AS credited_date
    FROM bill
    GROUP BY customer_id, offer
)
SELECT
    months.month AS period,
    customers.offer AS entity,
    AVG(CASE WHEN DATEDIFF('day', customers.check_date, credited.credited_date) <= 30 THEN 1.0 ELSE 0.0 END) AS value,
    SUM(CASE WHEN DATEDIFF('day', customers.check_date, credited.credited_date) <= 30 THEN 0 ELSE 1 END) AS late,
    COUNT(*) AS people
FROM months
JOIN customers ON customers.held_usd >= 100 AND DATEDIFF('day', customers.check_date, months.month) >= 30
LEFT JOIN credited ON credited.customer_id = customers.customer_id AND credited.offer = customers.offer
GROUP BY months.month, customers.offer
ORDER BY period, entity
