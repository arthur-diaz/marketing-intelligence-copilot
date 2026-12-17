WITH transactions AS (

    SELECT *
    FROM {{ ref('stg_transactions') }}

)

SELECT
    invoice_id,
    customer_id,
    stock_code,

    transaction_date,
    invoice_date,

    country,

    quantity,
    unit_price,
    line_amount,

    is_cancellation,
    is_negative_quantity,
    has_customer,

    CASE
        WHEN is_cancellation
            THEN 'cancellation'

        WHEN quantity < 0
            THEN 'negative_quantity'

        WHEN quantity > 0 AND unit_price > 0
            THEN 'positive_line'

        ELSE 'other'

    END AS line_type,

    source_sheet

FROM transactions