-- Actual cost as a share of budget, by budget line and month.
-- A bill belongs to the month the work was done. If it had not arrived by month end, it still counts.
SELECT
    budget.month AS period,
    budget.line AS entity,
    SUM(bills.amount) / NULLIF(MAX(budget.budget), 0) AS value,
    SUM(bills.amount) AS actual,
    COALESCE(SUM(CASE WHEN bills.received_date <= budget.month THEN bills.amount END), 0) AS received,
    MAX(budget.budget) AS budget
FROM budget
JOIN bills ON bills.month = budget.month AND bills.line = budget.line
GROUP BY budget.month, budget.line
ORDER BY period, entity
