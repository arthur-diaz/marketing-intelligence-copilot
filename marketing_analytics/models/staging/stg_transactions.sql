WITH source AS (

    SELECT *
    FROM {{ source('retail', 'transactions') }}

),

standardized AS (

    SELECT
        invoice_id,
        stock_code,

        NULLIF(TRIM(description), '') AS description,

        quantity,
        invoice_date,

        DATE(invoice_date) AS transaction_date,

        unit_price,
        customer_id,

        TRIM(country) AS country,

        source_sheet,

        STARTS_WITH(
            UPPER(invoice_id), 'C'
        ) AS is_cancellation,

        quantity < 0 AS is_negative_quantity,

        customer_id IS NOT NULL AS has_customer,

        quantity * unit_price AS line_amount

    FROM source

)

SELECT *
FROM standardized