WITH snapshots AS (

    SELECT
        DATE_ADD(
            MAX(order_date), INTERVAL 1 DAY
        ) AS snapshot_date

    FROM {{ ref('fct_orders') }}

),

orders AS (

    {{ repurchase_orders() }}

),

features AS (

    {{ repurchase_features() }}

)

SELECT *

FROM features