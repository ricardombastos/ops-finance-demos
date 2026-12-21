-- Incurred losses by line, accident quarter and development quarter.
-- The app adds these up along each row to build the claims triangle.
-- Accident periods older than the premium history are left out.
SELECT
    line,
    DATE_TRUNC('quarter', accident_month) AS accident_quarter,
    DATE_TRUNC('quarter', calendar_month) AS calendar_quarter,
    DATEDIFF('quarter', accident_month, calendar_month) AS dev_quarter,
    SUM(incurred) AS incurred
FROM claims
WHERE accident_month >= (SELECT MIN(month) FROM policies)
GROUP BY
    line,
    DATE_TRUNC('quarter', accident_month),
    DATE_TRUNC('quarter', calendar_month),
    DATEDIFF('quarter', accident_month, calendar_month)
ORDER BY line, accident_quarter, dev_quarter
