import google.auth

from google.auth import impersonated_credentials
from google.cloud import bigquery


PROJECT_ID = "marketing-intelligence-copilot"
LOCATION = "EU"

SERVICE_ACCOUNT = (
    "marketing-copilot-reader@"
    "marketing-intelligence-copilot.iam.gserviceaccount.com"
)

SCOPES = [
    "https://www.googleapis.com/auth/cloud-platform"
]


def create_bigquery_client() -> bigquery.Client:

    source_credentials, _ = google.auth.default(
        scopes=SCOPES,
    )

    credentials = impersonated_credentials.Credentials(
        source_credentials=source_credentials,
        target_principal=SERVICE_ACCOUNT,
        target_scopes=SCOPES,
        lifetime=900,
    )

    return bigquery.Client(
        project=PROJECT_ID,
        location=LOCATION,
        credentials=credentials,
    )


if __name__ == "__main__":

    client = create_bigquery_client()

    job_config = bigquery.QueryJobConfig(
        use_legacy_sql=False,
        maximum_bytes_billed=1024 ** 3,
    )

    result = client.query(
        "SELECT SESSION_USER() AS principal",
        job_config=job_config,
        job_retry=None,
    ).result()

    for row in result:

        print("Connexion réussie.")
        print(f"Identité BigQuery : {row.principal}")