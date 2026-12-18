import argparse
import json

from typing import Literal

from google.cloud import bigquery

from pydantic import BaseModel, Field, model_validator

from copilot.catalog import (
    PROJECT_ID,
    LOCATION,
    ALLOWED_TABLES,
    build_catalog
)

from copilot.sql_validator import validate_sql

from copilot.llm import GeminiClient

from copilot.prompts import SQL_GENERATION_PROMPT

from copilot.bigquery_client import create_bigquery_client


# Schéma de réponse

class SQLPlan(BaseModel):

    status: Literal[
        "ready",
        "needs_clarification",
        "unsupported"
    ]

    sql: str | None = Field(
        description="Requête SQL BigQuery ou null."
    )

    tables: list[str] = Field(
        description="Noms complets des tables utilisées."
    )

    explanation: str = Field(
        description="Explication de la logique proposée."
    )

    clarification_question: str | None = Field(
        description="Question de clarification ou null."
    )

    @model_validator(mode="after")
    def validate_consistency(self):

        if self.status == "ready":

            if not self.sql or not self.sql.strip():
                raise ValueError(
                    "Une requête SQL est obligatoire."
                )

            if not self.tables:
                raise ValueError(
                    "Au moins une table est nécessaire."
                )

            if self.clarification_question is not None:
                raise ValueError(
                    "Question de clarification inattendue."
                )

        else:

            if self.sql is not None:
                raise ValueError(
                    "Aucune requête SQL ne doit être générée."
                )

            if self.tables:
                raise ValueError(
                    "La liste des tables doit être vide."
                )

            if self.status == "needs_clarification":

                if not self.clarification_question:
                    raise ValueError(
                        "Question de clarification manquante."
                    )

            elif self.clarification_question is not None:

                raise ValueError(
                    "Question de clarification inattendue."
                )

        return self


# Générateur SQL

class SQLGenerator:

    def __init__(self):

        self.llm = GeminiClient()

        self.bigquery_client = create_bigquery_client()

        self.catalog = build_catalog(
            self.bigquery_client
        )

    def generate(self, question: str) -> SQLPlan:

        if not question.strip():

            raise ValueError(
                "La question ne peut pas être vide."
            )

        prompt = json.dumps(
            {
                "catalog": self.catalog,
                "question": question
            },
            ensure_ascii=False
        )

        plan = self.llm.generate_structured(

            prompt=prompt,

            system_instruction=SQL_GENERATION_PROMPT,

            response_schema=SQLPlan
        )

        unauthorized_tables = (
            set(plan.tables)
            - set(ALLOWED_TABLES)
        )

        if unauthorized_tables:

            raise ValueError(
                f"Tables non autorisées : "
                f"{unauthorized_tables}"
            )

        if plan.status == "ready":

            validate_sql(
                sql=plan.sql,
                expected_tables=plan.tables,
            )

        return plan


# Test en ligne de commande

if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "question",
        type=str
    )

    args = parser.parse_args()

    print("Chargement du catalogue...", flush=True)

    generator = SQLGenerator()

    print("Génération de la requête SQL...", flush=True)

    result = generator.generate(args.question)

    print(
        result.model_dump_json(indent=4)
    )