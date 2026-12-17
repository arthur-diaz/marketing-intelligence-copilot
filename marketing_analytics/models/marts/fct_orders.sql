WITH positive_lines AS (

    SELECT *

    FROM {{ ref('fct_order_lines') }}

    WHERE line_type = 'positive_line'

)

SELECT
    invoice_id,

    MIN(transaction_date) AS order_date,

    MIN(invoice_date) AS order_datetime,

    CASE
        WHEN COUNT(DISTINCT customer_id) = 1
        THEN MIN(customer_id)
        ELSE NULL
    END AS customer_id,

    COUNT(*) AS nb_order_lines,

    COUNT(DISTINCT stock_code) AS nb_distinct_products,

    SUM(quantity) AS total_quantity,

    SUM(line_amount) AS gross_positive_amount,

    COUNT(DISTINCT customer_id) AS nb_identified_customers,

    COUNT(DISTINCT transaction_date) AS nb_transaction_dates

FROM positive_lines

GROUP BY invoice_id