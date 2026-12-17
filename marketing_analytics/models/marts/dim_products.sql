WITH transactions AS (

    SELECT *
    FROM {{ ref('stg_transactions') }}

)

SELECT
    stock_code,
    description AS product_description

FROM transactions

QUALIFY ROW_NUMBER() OVER (
    PARTITION BY stock_code
    ORDER BY
        description IS NULL,
        invoice_date DESC,
        description DESC
) = 1