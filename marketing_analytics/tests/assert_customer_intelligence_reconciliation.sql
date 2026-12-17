WITH counts AS (

    SELECT

        (
            SELECT COUNT(*)
            FROM {{ ref('customer_rfm') }}
        ) AS nb_rfm,

        (
            SELECT COUNT(*)
            FROM {{ ref('customer_intelligence') }}
        ) AS nb_customer_intelligence

)

SELECT *

FROM counts

WHERE nb_rfm != nb_customer_intelligence