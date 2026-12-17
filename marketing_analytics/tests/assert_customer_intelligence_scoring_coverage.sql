WITH mart AS (

    SELECT *
    FROM {{ ref('customer_intelligence') }}

),

predictions AS (

    SELECT *
    FROM {{ source(
        'customer_scoring',
        'customer_predictions'
    ) }}

)

SELECT
    customer_id,
    as_of_date AS snapshot_date,
    'Missing prediction' AS issue

FROM mart

WHERE scoring_status = 'Missing prediction'

UNION ALL

SELECT
    customer_id,
    as_of_date AS snapshot_date,
    'Unexpected prediction' AS issue

FROM mart

WHERE is_scored

    AND recency_days NOT BETWEEN 1 AND 180

UNION ALL

SELECT
    p.customer_id,
    p.snapshot_date,
    'Orphan or stale prediction' AS issue

FROM predictions AS p

LEFT JOIN mart AS m

    ON p.customer_id = m.customer_id

    AND p.snapshot_date = m.as_of_date

WHERE m.customer_id IS NULL

UNION ALL

SELECT
    customer_id,
    as_of_date AS snapshot_date,
    'Invalid prediction' AS issue

FROM mart

WHERE is_scored

    AND (

        repurchase_probability IS NULL

        OR repurchase_probability NOT BETWEEN 0 AND 1

        OR score_decile IS NULL

        OR score_decile NOT BETWEEN 1 AND 10

    )