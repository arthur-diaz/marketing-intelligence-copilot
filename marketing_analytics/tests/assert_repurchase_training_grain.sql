SELECT
    snapshot_date,
    customer_id,
    COUNT(*) AS nb_rows

FROM {{ ref('repurchase_training_base') }}

GROUP BY
    snapshot_date,
    customer_id

HAVING COUNT(*) > 1