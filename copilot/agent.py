import argparse
import json
import logging

from dataclasses import dataclass, field, asdict

from copilot.sql_generator import SQLGenerator

from copilot.query_executor import (
    QueryExecutor,
    QueryResult,
)

from copilot.response_generator import ResponseGenerator


logger = logging.getLogger(__name__)


@dataclass
class AgentResponse:

    status: str
    question: str
    answer: str

    sql: str | None = None

    tables: tuple[str, ...] = ()

    query_result: QueryResult | None = None

    clarification_question: str | None = None

    limitations: list[str] = field(default_factory=list)

    chart: dict | None = None


class MarketingCopilot:

    def __init__(self):

        self.sql_generator = SQLGenerator()

        self.query_executor = QueryExecutor()

        self.response_generator = ResponseGenerator(
            llm=self.sql_generator.llm,
        )

    def ask(
        self,
        question: str,
    ) -> AgentResponse:

        question = question.strip()

        if not question:

            return AgentResponse(
                status="needs_clarification",
                question=question,
                answer="Veuillez saisir une question.",
            )

        # Étape 1 : génération SQL

        try:

            plan = self.sql_generator.generate(question)

        except Exception:

            logger.exception(
                "Erreur pendant la génération SQL."
            )

            return AgentResponse(
                status="error",
                question=question,
                answer=(
                    "Impossible de générer une requête SQL."
                ),
            )

        # Étape 2 : traitement des questions ambiguës

        if plan.status == "needs_clarification":

            return AgentResponse(
                status="needs_clarification",
                question=question,
                answer=(
                    plan.clarification_question
                    or plan.explanation
                ),
                clarification_question=(
                    plan.clarification_question
                ),
            )

        # Étape 3 : traitement des questions non supportées

        if plan.status == "unsupported":

            return AgentResponse(
                status="unsupported",
                question=question,
                answer=plan.explanation,
            )

        # Étape 4 : validation du plan

        if plan.status != "ready" or not plan.sql:

            return AgentResponse(
                status="error",
                question=question,
                answer="Le plan SQL généré est invalide.",
            )

        # Étape 5 : exécution BigQuery

        try:

            result = self.query_executor.execute(
                sql=plan.sql,
                expected_tables=plan.tables,
            )

        except Exception:

            logger.exception(
                "Erreur pendant l'exécution BigQuery."
            )

            return AgentResponse(
                status="error",
                question=question,
                answer=(
                    "La requête SQL n'a pas pu être exécutée."
                ),
                sql=plan.sql,
                tables=tuple(plan.tables),
            )

        # Étape 6 : gestion des résultats vides

        if not result.rows:

            return AgentResponse(
                status="answered",
                question=question,
                answer=(
                    "Aucune donnée ne correspond "
                    "aux critères de la requête."
                ),
                sql=result.sql,
                tables=result.tables,
                query_result=result,
            )

        # Étape 7 : génération de la réponse métier

        try:

            business_answer = (
                self.response_generator.generate(
                    question=question,
                    result=result,
                )
            )

        except Exception:

            logger.exception(
                "Erreur pendant la génération "
                "de la réponse métier."
            )

            return AgentResponse(
                status="partial",
                question=question,
                answer=(
                    "La requête BigQuery a été exécutée, "
                    "mais la synthèse IA est indisponible."
                ),
                sql=result.sql,
                tables=result.tables,
                query_result=result,
            )

        # Étape 8 : réponse finale

        limitations = business_answer.limitations.copy()

        if result.truncated:

            limitations.append(
                "Les résultats retournés sont incomplets."
            )

        return AgentResponse(
            status="answered",
            question=question,
            answer=business_answer.answer,
            sql=result.sql,
            tables=result.tables,
            query_result=result,
            limitations=limitations,
            chart=(
                business_answer.chart.model_dump()
                if business_answer.chart is not None
                else None
            ),
        )


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "question",
        type=str,
    )

    args = parser.parse_args()

    print("Initialisation du Marketing Intelligence Copilot...")

    agent = MarketingCopilot()

    print("Analyse de la question...")

    response = agent.ask(args.question)

    print(
        json.dumps(
            asdict(response),
            indent=4,
            ensure_ascii=False,
            default=str,
        )
    )