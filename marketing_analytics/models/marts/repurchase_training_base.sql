WITH bounds AS (

    SELECT
        MIN(transaction_date) AS min_date,
        MAX(transaction_date) AS max_date

    FROM {{ ref('dim_dates') }}

),

snapshots AS (

    SELECT snapshot_date

    FROM bounds

    CROSS JOIN UNNEST(
        GENERATE_DATE_ARRAY(
            DATE_TRUNC(min_date, MONTH),
            DATE_TRUNC(max_date, MONTH),
            INTERVAL 1 MONTH
        )
    ) AS snapshot_date

    WHERE DATE_SUB(
        snapshot_date, INTERVAL 180 DAY
    ) >= min_date

    AND DATE_ADD(
        snapshot_date, INTERVAL 90 DAY
    ) <= DATE_ADD(max_date, INTERVAL 1 DAY)

),

orders AS (

    {{ repurchase_orders() }}

),

features AS (

    {{ repurchase_features() }}

),

labels AS (

    SELECT
        s.snapshot_date,
        o.customer_id,

        IF(
            COUNTIF(
                o.order_date < DATE_ADD(
                    s.snapshot_date, INTERVAL 30 DAY
                )
            ) > 0,
            1,
            0
        ) AS target_30d,

        IF(
            COUNTIF(
                o.order_date < DATE_ADD(
                    s.snapshot_date, INTERVAL 60 DAY
                )
            ) > 0,
            1,
            0
        ) AS target_60d,

        1 AS target_90d

    FROM snapshots AS s

    INNER JOIN orders AS o

        ON o.order_date >= s.snapshot_date

        AND o.order_date < DATE_ADD(
            s.snapshot_date, INTERVAL 90 DAY
        )

    GROUP BY
        s.snapshot_date,
        o.customer_id

)

SELECT
    f.*,

    COALESCE(l.target_30d, 0) AS target_30d,
    COALESCE(l.target_60d, 0) AS target_60d,
    COALESCE(l.target_90d, 0) AS target_90d

FROM features AS f

LEFT JOIN labels AS l

    USING (snapshot_date, customer_id)