WITH transactions AS (

    SELECT *
    FROM {{ ref('stg_transactions') }}

    WHERE customer_id IS NOT NULL

)

SELECT
    customer_id,
    country AS latest_country

FROM transactions

QUALIFY ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY invoice_date DESC, country DESC
) = 1