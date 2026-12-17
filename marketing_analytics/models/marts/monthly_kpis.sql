WITH calendar AS (

    SELECT DISTINCT
        DATE_TRUNC(transaction_date, MONTH) AS month_start

    FROM {{ ref('dim_dates') }}

),

monthly_orders AS (

    SELECT
        DATE_TRUNC(order_date, MONTH) AS month_start,

        COUNT(*) AS nb_positive_orders,

        COUNT(DISTINCT customer_id)
            AS nb_active_identified_customers,

        COUNTIF(customer_id IS NOT NULL)
            AS nb_identified_orders,

        SUM(gross_positive_amount)
            AS gross_positive_amount

    FROM {{ ref('fct_orders') }}

    GROUP BY month_start

),

monthly_transactions AS (

    SELECT
        DATE_TRUNC(transaction_date, MONTH) AS month_start,

        SUM(line_amount) AS net_signed_amount,

        SUM(
            CASE
                WHEN line_type = 'cancellation'
                THEN line_amount
                ELSE 0
            END
        ) AS cancellation_amount,

        SUM(
            CASE
                WHEN line_type = 'negative_quantity'
                THEN line_amount
                ELSE 0
            END
        ) AS negative_quantity_amount

    FROM {{ ref('fct_order_lines') }}

    GROUP BY month_start

)

SELECT
    c.month_start,

    COALESCE(o.nb_positive_orders, 0)
        AS nb_positive_orders,

    COALESCE(o.nb_active_identified_customers, 0)
        AS nb_active_identified_customers,

    COALESCE(o.gross_positive_amount, 0)
        AS gross_positive_amount,

    COALESCE(t.net_signed_amount, 0)
        AS net_signed_amount,

    COALESCE(t.cancellation_amount, 0)
        AS cancellation_amount,

    COALESCE(t.negative_quantity_amount, 0)
        AS negative_quantity_amount,

    SAFE_DIVIDE(
        o.gross_positive_amount,
        o.nb_positive_orders
    ) AS average_order_value,

    SAFE_DIVIDE(
        o.nb_identified_orders,
        o.nb_positive_orders
    ) AS identified_order_rate

FROM calendar AS c

LEFT JOIN monthly_orders AS o
    ON c.month_start = o.month_start

LEFT JOIN monthly_transactions AS t
    ON c.month_start = t.month_start