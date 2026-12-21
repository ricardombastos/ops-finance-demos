-- Trucking claims per 100 insured units, annualized, by region.
-- Claims reported in the trailing 3 months, times 4, over units in force.
WITH bound AS (
    SELECT month AS period, region, SUM(policies_bound) AS units_bound
    FROM policies
    WHERE line = 'Trucking auto liability'
    GROUP BY month, region
),
in_force AS (
    SELECT
        period,
        region,
        SUM(units_bound) OVER (PARTITION BY region ORDER BY period ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) AS units_in_force,
        ROW_NUMBER() OVER (PARTITION BY region ORDER BY period) AS months_of_history
    FROM bound
),
reported AS (
    SELECT calendar_month AS period, region, SUM(claim_count) AS claims
    FROM claims
    WHERE line = 'Trucking auto liability'
    GROUP BY calendar_month, region
),
joined AS (
    SELECT
        f.period,
        f.region,
        f.units_in_force,
        f.months_of_history,
        SUM(COALESCE(r.claims, 0)) OVER (PARTITION BY f.region ORDER BY f.period ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS claims_3m
    FROM in_force f
    LEFT JOIN reported r ON r.period = f.period AND r.region = f.region
)
SELECT
    period,
    region AS entity,
    claims_3m * 4.0 * 100 / NULLIF(units_in_force, 0) AS value,
    claims_3m,
    units_in_force
FROM joined
WHERE months_of_history >= 12
ORDER BY period, entity
