WITH bounds AS (

    SELECT
        CASE
            WHEN MIN(transaction_date) =
                DATE_TRUNC(MIN(transaction_date), MONTH)

            THEN DATE_TRUNC(MIN(transaction_date), MONTH)

            ELSE DATE_ADD(
                DATE_TRUNC(MIN(transaction_date), MONTH),
                INTERVAL 1 MONTH
            )
        END AS first_complete_month,

        CASE
            WHEN MAX(transaction_date) =
                LAST_DAY(MAX(transaction_date))

            THEN DATE_TRUNC(MAX(transaction_date), MONTH)

            ELSE DATE_SUB(
                DATE_TRUNC(MAX(transaction_date), MONTH),
                INTERVAL 1 MONTH
            )
        END AS last_complete_month

    FROM {{ ref('dim_dates') }}

),

customer_activity AS (

    SELECT DISTINCT
        customer_id,

        DATE_TRUNC(order_date, MONTH) AS activity_month

    FROM {{ ref('fct_orders') }}

    WHERE customer_id IS NOT NULL

),

customer_cohorts AS (

    SELECT
        customer_id,

        MIN(activity_month) AS cohort_month

    FROM customer_activity

    GROUP BY customer_id

),

cohort_sizes AS (

    SELECT
        cohort_month,

        COUNT(*) AS cohort_size

    FROM customer_cohorts

    GROUP BY cohort_month

),

cohort_activity AS (

    SELECT
        c.cohort_month,
        a.activity_month,

        COUNT(*) AS active_customers

    FROM customer_activity AS a

    INNER JOIN customer_cohorts AS c
        ON a.customer_id = c.customer_id

    GROUP BY
        c.cohort_month,
        a.activity_month

),

cohort_grid AS (

    SELECT
        s.cohort_month,
        s.cohort_size,
        activity_month

    FROM cohort_sizes AS s

    CROSS JOIN bounds AS b

    CROSS JOIN UNNEST(
        GENERATE_DATE_ARRAY(
            s.cohort_month,
            b.last_complete_month,
            INTERVAL 1 MONTH
        )
    ) AS activity_month

    WHERE s.cohort_month >= b.first_complete_month

      AND s.cohort_month <= b.last_complete_month

)

SELECT
    g.cohort_month,

    g.activity_month,

    DATE_DIFF(
        g.activity_month,
        g.cohort_month,
        MONTH
    ) AS month_number,

    g.cohort_size,

    COALESCE(a.active_customers, 0)
        AS active_customers,

    SAFE_DIVIDE(
        COALESCE(a.active_customers, 0),
        g.cohort_size
    ) AS retention_rate

FROM cohort_grid AS g

LEFT JOIN cohort_activity AS a

    ON g.cohort_month = a.cohort_month

    AND g.activity_month = a.activity_month