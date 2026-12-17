SELECT *

FROM {{ ref('fct_orders') }}

WHERE nb_identified_customers > 1

   OR nb_transaction_dates != 1