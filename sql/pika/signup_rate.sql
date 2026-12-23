-- Share of visits that sign up, by landing page and month, for paid traffic.
SELECT
    month AS period,
    landing_page AS entity,
    SUM(signups) * 1.0 / NULLIF(SUM(visits), 0) AS value,
    SUM(signups) AS signups,
    SUM(visits) AS visits
FROM visits
GROUP BY month, landing_page
ORDER BY period, entity
