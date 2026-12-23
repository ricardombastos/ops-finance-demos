-- Clicks per 1,000 views, by channel and month. This is the step the ad itself controls.
SELECT
    month AS period,
    channel AS entity,
    SUM(clicks) * 1000.0 / NULLIF(SUM(views), 0) AS value,
    SUM(clicks) AS clicks,
    SUM(views) AS views
FROM ads
GROUP BY month, channel
ORDER BY period, entity
