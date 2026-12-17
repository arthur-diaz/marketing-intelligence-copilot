SELECT
    cohort_month,
    month_number,
    COUNT(*) AS nb_rows

FROM {{ ref('cohort_retention') }}

GROUP BY
    cohort_month,
    month_number

HAVING COUNT(*) > 1