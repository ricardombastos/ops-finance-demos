-- Written premium by month, vertical and channel.
SELECT month AS period, vertical, channel, SUM(written_premium) AS written_premium
FROM policies
GROUP BY month, vertical, channel
ORDER BY period, vertical, channel
