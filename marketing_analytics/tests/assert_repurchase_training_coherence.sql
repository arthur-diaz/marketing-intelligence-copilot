SELECT *

FROM {{ ref('repurchase_training_base') }}

WHERE target_30d > target_60d

   OR target_60d > target_90d

   OR orders_30d > orders_60d

   OR orders_60d > orders_90d

   OR orders_90d > orders_180d

   OR orders_180d <= 0

   OR recency_days < 1

   OR recency_days > 180