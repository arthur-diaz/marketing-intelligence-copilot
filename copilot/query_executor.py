import argparse
import json

from dataclasses import dataclass, asdict
from typing import Any

from google.cloud import bigquery

from copilot.sql_validator import validate_sql
from copilot.bigquery_client import create_bigquery_client


PROJECT_ID = "marketing-intelligence-copilot"
LOCATION = "EU"

MAX_BYTES_BILLED = 1024 ** 3
MAX_RESULT_ROWS = 100
JOB_TIMEOUT_MS = 60_000


class QueryExecutionError(RuntimeError):
    pass


@dataclass(frozen=True)
class QueryEstimate:
    sql: str
    tables: tuple[str, ...]
    estimated_bytes: int
    statement_type: str


@dataclass
class QueryResult:
    sql: str
    tables: tuple[str, ...]
    columns: list[str]
    rows: list[dict[str, Any]]
    total_rows: int
    returned_rows: int
    truncated: bool
    estimated_bytes: int
    total_bytes_processed: int | None
    total_bytes_billed: int | None
    cache_hit: bool | None
    job_id: str | None


class QueryExecutor:

    def __init__(
        self,
        client: bigquery.Client | None = None,
    ):
        self.client = (
            client
            if client is not None
            else create_bigquery_client()
        )

    def dry_run(
        self,
        sql: str,
        expected_tables: list[str] | None = None,
    ) -> QueryEstimate:

        # Validation SQL locale

        validated = validate_sql(
            sql=sql,
            expected_tables=expected_tables,
        )

        # Configuration du dry run

        job_config = bigquery.QueryJobConfig(
            dry_run=True,
            use_query_cache=False,
            use_legacy_sql=False,
        )

        # Validation par BigQuery

        dry_run_job = self.client.query(
            validated.sql,
            job_config=job_config,
            location=LOCATION,
            job_retry=None,
        )

        # Contrôle du type de requête

        if dry_run_job.statement_type != "SELECT":
            raise QueryExecutionError(
                "BigQuery n'a pas confirmé une requête SELECT."
            )

        estimated_bytes = dry_run_job.total_bytes_processed

        if estimated_bytes is None:
            raise QueryExecutionError(
                "Impossible d'estimer le volume de données."
            )

        # Contrôle du volume estimé

        if estimated_bytes > MAX_BYTES_BILLED:

            raise QueryExecutionError(
                f"Requête trop volumineuse : "
                f"{estimated_bytes / 1024**3:.2f} Gio. "
                f"Limite autorisée : "
                f"{MAX_BYTES_BILLED / 1024**3:.2f} Gio."
            )

        return QueryEstimate(
            sql=validated.sql,
            tables=validated.tables,
            estimated_bytes=estimated_bytes,
            statement_type=dry_run_job.statement_type,
        )

    def execute(
        self,
        sql: str,
        expected_tables: list[str] | None = None,
    ) -> QueryResult:

        # Validation et estimation avant exécution

        estimate = self.dry_run(
            sql=sql,
            expected_tables=expected_tables,
        )

        # Configuration de la requête réelle

        job_config = bigquery.QueryJobConfig(
            use_legacy_sql=False,
            use_query_cache=True,
            maximum_bytes_billed=MAX_BYTES_BILLED,
            job_timeout_ms=JOB_TIMEOUT_MS,
        )

        # Exécution BigQuery

        query_job = self.client.query(
            estimate.sql,
            job_config=job_config,
            location=LOCATION,
            job_retry=None,
        )

        # Récupération des résultats

        result = query_job.result(
            max_results=MAX_RESULT_ROWS,
            timeout=90,
            job_retry=None,
        )

        columns = [
            field.name
            for field in result.schema
        ]

        rows = [
            dict(row.items())
            for row in result
        ]

        total_rows = result.total_rows
        returned_rows = len(rows)

        return QueryResult(
            sql=estimate.sql,
            tables=estimate.tables,
            columns=columns,
            rows=rows,
            total_rows=total_rows,
            returned_rows=returned_rows,
            truncated=total_rows > returned_rows,
            estimated_bytes=estimate.estimated_bytes,
            total_bytes_processed=query_job.total_bytes_processed,
            total_bytes_billed=query_job.total_bytes_billed,
            cache_hit=query_job.cache_hit,
            job_id=query_job.job_id,
        )


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--example",
        choices=["sales", "customers"],
        default="sales",
    )

    parser.add_argument(
        "--execute",
        action="store_true",
    )

    args = parser.parse_args()

    examples = {
        "sales": {
            "sql": """
                SELECT gross_positive_amount
                FROM
                    `marketing-intelligence-copilot.marketing_marts.monthly_kpis`
                WHERE month_start = DATE '2010-11-01'
            """,
            "tables": [
                "marketing-intelligence-copilot.marketing_marts.monthly_kpis"
            ],
        },
        "customers": {
            "sql": """
                SELECT
                    customer_id,
                    repurchase_probability
                FROM
                    `marketing-intelligence-copilot.marketing_marts.customer_intelligence`
                WHERE repurchase_probability IS NOT NULL
                    AND prediction_horizon_days = 30
                ORDER BY repurchase_probability DESC
                LIMIT 10
            """,
            "tables": [
                "marketing-intelligence-copilot.marketing_marts.customer_intelligence"
            ],
        },
    }

    example = examples[args.example]

    executor = QueryExecutor()

    if args.execute:

        print("Exécution de la requête BigQuery...")

        output = executor.execute(
            sql=example["sql"],
            expected_tables=example["tables"],
        )

    else:

        print("Validation BigQuery — Dry run...")

        output = executor.dry_run(
            sql=example["sql"],
            expected_tables=example["tables"],
        )

    print(
        json.dumps(
            asdict(output),
            indent=4,
            ensure_ascii=False,
            default=str,
        )
    )