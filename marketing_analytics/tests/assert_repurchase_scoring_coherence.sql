SELECT *

FROM {{ ref('repurchase_scoring_base') }}

WHERE
    recency_days NOT BETWEEN 1 AND 180

    OR orders_180d <= 0

    OR orders_30d < 0

    OR orders_30d > orders_60d

    OR orders_60d > orders_90d

    OR orders_90d > orders_180d

    OR active_days_180d <= 0

    OR active_days_180d > orders_180d

    OR monetary_30d < 0

    OR monetary_30d > monetary_90d

    OR monetary_90d > monetary_180d

    OR average_order_value_180d <= 0

    OR recency_days IS NULL

    OR orders_180d IS NULL

    OR monetary_180d IS NULL