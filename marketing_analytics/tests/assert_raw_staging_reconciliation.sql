WITH raw_metrics AS (

    SELECT
        COUNT(*) AS nb_rows,
        SUM(quantity * unit_price) AS total_amount

    FROM {{ source('retail', 'transactions') }}

),

staging_metrics AS (

    SELECT
        COUNT(*) AS nb_rows,
        SUM(line_amount) AS total_amount

    FROM {{ ref('stg_transactions') }}

)

SELECT
    raw_metrics.nb_rows AS raw_rows,
    staging_metrics.nb_rows AS staging_rows,
    raw_metrics.total_amount AS raw_amount,
    staging_metrics.total_amount AS staging_amount

FROM raw_metrics

CROSS JOIN staging_metrics

WHERE raw_metrics.nb_rows != staging_metrics.nb_rows

   OR raw_metrics.total_amount
      IS DISTINCT FROM staging_metrics.total_amount