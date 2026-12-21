-- Earned premium by line and quarter, to turn ultimate losses into a loss ratio.
SELECT
    line,
    DATE_TRUNC('quarter', month) AS accident_quarter,
    SUM(earned_premium) AS earned_premium
FROM policies
GROUP BY line, DATE_TRUNC('quarter', month)
ORDER BY line, accident_quarter
