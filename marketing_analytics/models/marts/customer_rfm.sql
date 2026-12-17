WITH reference_date AS (

    SELECT
        DATE_ADD(
            MAX(order_date),
            INTERVAL 1 DAY
        ) AS as_of_date

    FROM {{ ref('fct_orders') }}

),

customer_metrics AS (

    SELECT
        o.customer_id,

        r.as_of_date,

        MIN(o.order_date) AS first_order_date,

        MAX(o.order_date) AS last_order_date,

        DATE_DIFF(
            r.as_of_date,
            MAX(o.order_date),
            DAY
        ) AS recency_days,

        COUNTIF(
            o.order_date >= DATE_SUB(
                r.as_of_date,
                INTERVAL 365 DAY
            )
        ) AS frequency_365d,

        SUM(
            CASE
                WHEN o.order_date >= DATE_SUB(
                    r.as_of_date,
                    INTERVAL 365 DAY
                )
                THEN o.gross_positive_amount
                ELSE 0
            END
        ) AS monetary_365d

    FROM {{ ref('fct_orders') }} AS o

    CROSS JOIN reference_date AS r

    WHERE o.customer_id IS NOT NULL

      AND o.order_date < r.as_of_date

    GROUP BY
        o.customer_id,
        r.as_of_date

),

scoring AS (

    SELECT
        *,

        CAST(CEIL(
            5 * CUME_DIST() OVER (
                ORDER BY recency_days DESC
            )
        ) AS INT64) AS r_score,

        CASE
            WHEN frequency_365d = 0 THEN 1
            ELSE CAST(CEIL(
                5 * CUME_DIST() OVER (
                    ORDER BY frequency_365d ASC
                )
            ) AS INT64)
        END AS f_score,

        CASE
            WHEN monetary_365d = 0 THEN 1
            ELSE CAST(CEIL(
                5 * CUME_DIST() OVER (
                    ORDER BY monetary_365d ASC
                )
            ) AS INT64)
        END AS m_score

    FROM customer_metrics

),

segmentation AS (

    SELECT
        *,

        CONCAT(
            CAST(r_score AS STRING),
            CAST(f_score AS STRING),
            CAST(m_score AS STRING)
        ) AS rfm_code,

        r_score + f_score + m_score AS rfm_total,

        CASE

            WHEN frequency_365d = 0
                THEN 'Dormant'

            WHEN recency_days <= 30
                AND frequency_365d = 1
                AND DATE_DIFF(
                    as_of_date,
                    first_order_date,
                    DAY
                ) <= 30
                THEN 'New Customers'

            WHEN r_score >= 4
                AND f_score >= 4
                AND m_score >= 4
                AND frequency_365d >= 2
                THEN 'Champions'

            WHEN r_score <= 2
                AND (f_score >= 3 OR m_score >= 4)
                THEN 'At Risk'

            WHEN r_score >= 3
                AND f_score >= 4
                AND frequency_365d >= 2
                THEN 'Loyal Customers'

            WHEN r_score >= 4
                THEN 'Promising'

            ELSE 'Other'

        END AS segment

    FROM scoring

)

SELECT *
FROM segmentation