SELECT customer_id

FROM {{ ref('customer_intelligence') }}

GROUP BY customer_id

HAVING COUNT(*) > 1

    OR customer_id IS NULL