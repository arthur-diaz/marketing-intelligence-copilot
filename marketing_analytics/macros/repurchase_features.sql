{% macro repurchase_orders() %}

    SELECT
        customer_id,
        order_date,
        gross_positive_amount

    FROM {{ ref('fct_orders') }}

    WHERE customer_id IS NOT NULL

{% endmacro %}


{% macro repurchase_features(
    snapshots_cte='snapshots',
    orders_cte='orders'
) %}

    SELECT
        s.snapshot_date,
        o.customer_id,

        DATE_DIFF(
            s.snapshot_date,
            MAX(o.order_date),
            DAY
        ) AS recency_days,

        COUNTIF(
            o.order_date >= DATE_SUB(
                s.snapshot_date, INTERVAL 30 DAY
            )
        ) AS orders_30d,

        COUNTIF(
            o.order_date >= DATE_SUB(
                s.snapshot_date, INTERVAL 60 DAY
            )
        ) AS orders_60d,

        COUNTIF(
            o.order_date >= DATE_SUB(
                s.snapshot_date, INTERVAL 90 DAY
            )
        ) AS orders_90d,

        COUNT(*) AS orders_180d,

        SUM(
            IF(
                o.order_date >= DATE_SUB(
                    s.snapshot_date, INTERVAL 30 DAY
                ),
                o.gross_positive_amount,
                0
            )
        ) AS monetary_30d,

        SUM(
            IF(
                o.order_date >= DATE_SUB(
                    s.snapshot_date, INTERVAL 90 DAY
                ),
                o.gross_positive_amount,
                0
            )
        ) AS monetary_90d,

        SUM(
            o.gross_positive_amount
        ) AS monetary_180d,

        AVG(
            o.gross_positive_amount
        ) AS average_order_value_180d,

        COUNT(DISTINCT o.order_date)
            AS active_days_180d

    FROM {{ snapshots_cte }} AS s

    INNER JOIN {{ orders_cte }} AS o

        ON o.order_date >= DATE_SUB(
            s.snapshot_date, INTERVAL 180 DAY
        )

        AND o.order_date < s.snapshot_date

    GROUP BY
        s.snapshot_date,
        o.customer_id

{% endmacro %}