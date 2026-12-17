WITH segment_metrics AS (

    SELECT
        segment,

        COUNT(*) AS nb_customers,

        AVG(recency_days) AS avg_recency,

        AVG(frequency_365d) AS avg_frequency,

        AVG(monetary_365d) AS avg_monetary,

        SUM(monetary_365d) AS total_monetary

    FROM {{ ref('customer_rfm') }}

    GROUP BY segment

)

SELECT
    *,

    SAFE_DIVIDE(
        nb_customers,
        SUM(nb_customers) OVER ()
    ) AS customer_share,

    SAFE_DIVIDE(
        total_monetary,
        SUM(total_monetary) OVER ()
    ) AS monetary_share

FROM segment_metrics