-- What all software seats cost in a month, and how much of it pays for seats nobody uses.
SELECT
    month AS period,
    'All tools' AS entity,
    SUM(seats_paid * seat_price) AS value,
    SUM((seats_paid - seats_used) * seat_price) AS unused_cost,
    SUM(seats_paid - seats_used) AS unused_seats
FROM software
GROUP BY month
ORDER BY period
