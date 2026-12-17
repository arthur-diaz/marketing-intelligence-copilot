WITH date_bounds AS (

    SELECT
        MIN(transaction_date) AS min_date,
        MAX(transaction_date) AS max_date

    FROM {{ ref('stg_transactions') }}

),

calendar AS (

    SELECT transaction_date

    FROM date_bounds

    CROSS JOIN UNNEST(
        GENERATE_DATE_ARRAY(min_date, max_date)
    ) AS transaction_date

)

SELECT
    transaction_date,

    EXTRACT(YEAR FROM transaction_date) AS year,

    EXTRACT(QUARTER FROM transaction_date) AS quarter,

    EXTRACT(MONTH FROM transaction_date) AS month,

    EXTRACT(ISOYEAR FROM transaction_date) AS iso_year,

    EXTRACT(ISOWEEK FROM transaction_date) AS iso_week,

    FORMAT_DATE(
        '%Y-%m', transaction_date
    ) AS year_month,

    EXTRACT(DAYOFWEEK FROM transaction_date)
        IN (1, 7) AS is_weekend

FROM calendar