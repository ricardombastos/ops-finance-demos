-- Average days to clear a buyer's security review, by buyer type and the month it cleared.
SELECT
    LAST_DAY(cleared_date) AS period,
    buyer_type AS entity,
    AVG(DATEDIFF('day', opened_date, cleared_date)) AS value,
    COUNT(*) AS reviews
FROM security_reviews
WHERE cleared_date IS NOT NULL
GROUP BY LAST_DAY(cleared_date), buyer_type
ORDER BY period, entity
