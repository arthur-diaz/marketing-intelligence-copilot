import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from google.cloud import bigquery


# Configuration

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PROJECT_ID = "marketing-intelligence-copilot"
LOCATION = "EU"

SOURCE_TABLE = (
    f"{PROJECT_ID}.marketing_marts.repurchase_scoring_base"
)

DESTINATION_DATASET = f"{PROJECT_ID}.marketing_scores"

DESTINATION_TABLE = (
    f"{DESTINATION_DATASET}.customer_predictions"
)

MODEL_PATH = (
    PROJECT_ROOT / "artifacts" / "repurchase_model_v1.pkl"
)

METADATA_PATH = (
    PROJECT_ROOT / "artifacts" / "repurchase_model_v1.json"
)


# Chargement du modèle

def load_model():

    with open(METADATA_PATH, encoding="utf-8") as file:
        metadata = json.load(file)

    model = joblib.load(MODEL_PATH)

    features = metadata["features"]

    if list(model.booster_.feature_name()) != features:
        raise ValueError(
            "Les variables du modèle et des métadonnées diffèrent."
        )

    if not np.array_equal(model.classes_, [0, 1]):
        raise ValueError(
            "Les classes du modèle sont incorrectes."
        )

    return model, metadata


# Chargement des données

def load_scoring_data(client):

    query = f"""
        SELECT *
        FROM `{SOURCE_TABLE}`
        ORDER BY snapshot_date, customer_id
    """

    job_config = bigquery.QueryJobConfig(
        maximum_bytes_billed=2 * 1024**3
    )

    df = client.query(
        query,
        job_config=job_config
    ).to_dataframe(
        create_bqstorage_client=False
    )

    return df


# Scoring des clients

def score_customers(df, model, metadata):

    features = metadata["features"]

    if df.empty:
        raise ValueError("La base de scoring est vide.")

    if df[["snapshot_date", "customer_id"]].isna().any().any():
        raise ValueError("Identifiants ou dates manquants.")

    if df.duplicated(
        subset=["snapshot_date", "customer_id"]
    ).any():
        raise ValueError("Clients dupliqués.")

    if df["snapshot_date"].nunique() != 1:
        raise ValueError("Plusieurs dates de scoring détectées.")

    missing_features = set(features) - set(df.columns)

    if missing_features:
        raise ValueError(
            f"Variables manquantes : {missing_features}"
        )

    X = df[features].astype(float)

    if not np.isfinite(X.to_numpy()).all():
        raise ValueError(
            "La base contient des valeurs non finies."
        )

    probabilities = model.predict_proba(X)[:, 1]

    if not np.isfinite(probabilities).all():
        raise ValueError("Probabilités non finies.")

    if not ((probabilities >= 0) & (probabilities <= 1)).all():
        raise ValueError("Probabilités hors limites.")

    df_scores = df[
        ["snapshot_date", "customer_id"]
    ].copy()

    df_scores["snapshot_date"] = pd.to_datetime(
        df_scores["snapshot_date"]
    ).dt.date

    df_scores["customer_id"] = (
        df_scores["customer_id"].astype(str)
    )

    df_scores["repurchase_probability"] = probabilities

    df_scores["model_version"] = metadata["model_version"]

    df_scores["prediction_horizon_days"] = metadata[
        "prediction_horizon_days"
    ]

    df_scores["scored_at"] = pd.Timestamp.now(tz="UTC")

    # Contributions SHAP individuelles

    contributions = model.booster_.predict(
        X,
        pred_contrib=True
    )

    shap_values = contributions[:, :-1]

    base_values = contributions[:, -1]

    raw_scores = model.booster_.predict(
        X,
        raw_score=True
    )

    np.testing.assert_allclose(
        base_values + shap_values.sum(axis=1),
        raw_scores,
        rtol=1e-8,
        atol=1e-8
    )

    df_scores["shap_base_value"] = base_values
    df_scores["prediction_log_odds"] = raw_scores

    # Trois variables les plus influentes

    top_indices = np.argsort(
        -np.abs(shap_values),
        axis=1,
        kind="stable"
    )[:, :3]

    rows = np.arange(len(X))

    feature_names = np.array(features)
    feature_values = X.to_numpy()

    for i in range(3):

        indices = top_indices[:, i]

        df_scores[f"top_feature_{i + 1}"] = (
            feature_names[indices]
        )

        df_scores[f"top_feature_{i + 1}_value"] = (
            feature_values[rows, indices]
        )

        df_scores[f"top_feature_{i + 1}_shap"] = (
            shap_values[rows, indices]
        )

    # Classement et déciles

    df_scores = df_scores.sort_values(
        [
            "snapshot_date",
            "repurchase_probability",
            "customer_id"
        ],
        ascending=[True, False, True]
    ).reset_index(drop=True)

    df_scores["score_rank"] = (
        df_scores
        .groupby("snapshot_date")
        .cumcount() + 1
    )

    snapshot_size = (
        df_scores
        .groupby("snapshot_date")["customer_id"]
        .transform("size")
    )

    df_scores["score_decile"] = (
        1 + (df_scores["score_rank"] - 1) * 10
        // snapshot_size
    ).astype(int)

    return df_scores


# Enregistrement dans BigQuery

def publish_scores(client, df_scores, replace=False):

    dataset = bigquery.Dataset(DESTINATION_DATASET)

    dataset.location = LOCATION

    dataset = client.create_dataset(
        dataset,
        exists_ok=True
    )

    if dataset.location.upper() != LOCATION:
        raise ValueError("Localisation du dataset incorrecte.")

    schema = [

        bigquery.SchemaField("snapshot_date", "DATE"),
        bigquery.SchemaField("customer_id", "STRING"),

        bigquery.SchemaField(
            "repurchase_probability", "FLOAT64"
        ),

        bigquery.SchemaField("model_version", "STRING"),

        bigquery.SchemaField(
            "prediction_horizon_days", "INT64"
        ),

        bigquery.SchemaField("scored_at", "TIMESTAMP"),

        bigquery.SchemaField("shap_base_value", "FLOAT64"),

        bigquery.SchemaField(
            "prediction_log_odds", "FLOAT64"
        ),

        bigquery.SchemaField("score_rank", "INT64"),
        bigquery.SchemaField("score_decile", "INT64")
    ]

    for i in range(1, 4):

        schema.extend([

            bigquery.SchemaField(
                f"top_feature_{i}", "STRING"
            ),

            bigquery.SchemaField(
                f"top_feature_{i}_value", "FLOAT64"
            ),

            bigquery.SchemaField(
                f"top_feature_{i}_shap", "FLOAT64"
            )
        ])

    write_disposition = (
        bigquery.WriteDisposition.WRITE_TRUNCATE
        if replace
        else bigquery.WriteDisposition.WRITE_EMPTY
    )

    job_config = bigquery.LoadJobConfig(
        schema=schema,
        write_disposition=write_disposition
    )

    job = client.load_table_from_dataframe(
        df_scores,
        DESTINATION_TABLE,
        job_config=job_config
    )

    job.result()

    table = client.get_table(DESTINATION_TABLE)

    if table.num_rows != len(df_scores):
        raise RuntimeError(
            "Nombre de lignes chargées incorrect."
        )

    print(f"\nTable : {DESTINATION_TABLE}")
    print(f"Lignes enregistrées : {table.num_rows:,}")


# Programme principal

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--publish",
        action="store_true"
    )

    parser.add_argument(
        "--replace",
        action="store_true"
    )

    args = parser.parse_args()

    if args.replace and not args.publish:
        parser.error("--replace nécessite --publish")

    client = bigquery.Client(
        project=PROJECT_ID,
        location=LOCATION
    )

    model, metadata = load_model()

    print("Modèle chargé avec succès.")

    df = load_scoring_data(client)

    print(f"Clients récupérés : {len(df):,}")

    df_scores = score_customers(
        df,
        model,
        metadata
    )

    print(f"Clients scorés : {len(df_scores):,}")

    print("\nRésumé des probabilités :")

    print(
        df_scores["repurchase_probability"]
        .describe()
        .round(4)
    )

    print("\nDistribution des déciles :")

    print(
        df_scores
        .groupby("score_decile")
        .agg(
            nb_customers=("customer_id", "size"),
            avg_probability=(
                "repurchase_probability", "mean"
            ),
            min_probability=(
                "repurchase_probability", "min"
            ),
            max_probability=(
                "repurchase_probability", "max"
            )
        )
        .round(4)
        .to_string()
    )

    print("\nTop 10 des clients :")

    print(
        df_scores[
            [
                "customer_id",
                "repurchase_probability",
                "score_decile",
                "top_feature_1",
                "top_feature_1_value",
                "top_feature_1_shap"
            ]
        ].head(10).to_string(index=False)
    )

    if args.publish:

        publish_scores(
            client,
            df_scores,
            replace=args.replace
        )

    else:

        print(
            "\nMode aperçu : "
            "aucune donnée écrite dans BigQuery."
        )


if __name__ == "__main__":

    main()