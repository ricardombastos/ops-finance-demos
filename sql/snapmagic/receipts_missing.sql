-- Money spent in the month with no receipt by month end, by team.
SELECT
    month AS period,
    team AS entity,
    SUM(CASE WHEN receipt_date IS NULL OR receipt_date > month THEN amount ELSE 0 END) AS value,
    SUM(CASE WHEN receipt_date IS NULL OR receipt_date > month THEN 1 ELSE 0 END) AS expenses_missing,
    SUM(amount) AS spent
FROM expenses
GROUP BY month, team
ORDER BY period, entity
