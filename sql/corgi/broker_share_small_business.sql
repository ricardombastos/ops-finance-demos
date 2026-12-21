-- Share of small-business written premium that comes through brokers.
SELECT
    month AS period,
    'Small business' AS entity,
    SUM(CASE WHEN channel = 'Broker' THEN written_premium ELSE 0 END) / NULLIF(SUM(written_premium), 0) AS value,
    SUM(CASE WHEN channel = 'Broker' THEN written_premium ELSE 0 END) AS broker_premium,
    SUM(written_premium) AS total_premium
FROM policies
WHERE vertical = 'Small business'
GROUP BY month
ORDER BY period
