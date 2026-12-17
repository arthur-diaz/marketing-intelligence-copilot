WITH rfm AS (

    SELECT *
    FROM {{ ref('customer_rfm') }}

),

predictions AS (

    SELECT *
    FROM {{ source(
        'customer_scoring',
        'customer_predictions'
    ) }}

)

SELECT
    r.*,

    p.customer_id IS NOT NULL AS is_scored,

    CASE

        WHEN p.customer_id IS NOT NULL
            THEN 'Scored'

        WHEN r.recency_days BETWEEN 1 AND 180
            THEN 'Missing prediction'

        ELSE 'Not eligible'

    END AS scoring_status,

    p.snapshot_date AS scoring_snapshot_date,

    p.repurchase_probability,

    p.score_rank,
    p.score_decile,

    p.model_version,
    p.prediction_horizon_days,
    p.scored_at,

    p.shap_base_value,
    p.prediction_log_odds,

    p.top_feature_1,
    p.top_feature_1_value,
    p.top_feature_1_shap,

    p.top_feature_2,
    p.top_feature_2_value,
    p.top_feature_2_shap,

    p.top_feature_3,
    p.top_feature_3_value,
    p.top_feature_3_shap

FROM rfm AS r

LEFT JOIN predictions AS p

    ON r.customer_id = p.customer_id

    AND r.as_of_date = p.snapshot_date