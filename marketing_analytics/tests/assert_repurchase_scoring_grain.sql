SELECT
    snapshot_date,
    customer_id

FROM {{ ref('repurchase_scoring_base') }}

GROUP BY
    snapshot_date,
    customer_id

HAVING COUNT(*) > 1

    OR snapshot_date IS NULL

    OR customer_id IS NULL