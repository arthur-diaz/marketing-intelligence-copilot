SELECT *

FROM {{ ref('cohort_retention') }}

WHERE retention_rate < 0

   OR retention_rate > 1

   OR active_customers > cohort_size

   OR active_customers < 0

   OR cohort_size <= 0

   OR month_number < 0

   OR (
       month_number = 0
       AND active_customers != cohort_size
   )