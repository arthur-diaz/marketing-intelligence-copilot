import json

from pydantic import BaseModel

from copilot.llm import GeminiClient
from copilot.prompts import RESPONSE_GENERATION_PROMPT
from copilot.query_executor import QueryResult
from copilot.visualization import ChartSpec

MAX_PAYLOAD_CHARS = 40_000


class BusinessAnswer(BaseModel):
    answer: str
    limitations: list[str]
    chart: ChartSpec | None = None


class ResponseGenerator:

    def __init__(
        self,
        llm: GeminiClient | None = None,
    ):
        self.llm = llm if llm is not None else GeminiClient()

    def generate(
        self,
        question: str,
        result: QueryResult,
    ) -> BusinessAnswer:

        # Préparation du contexte

        payload = {
            "question": question,
            "sql": result.sql,
            "tables": result.tables,
            "columns": result.columns,
            "rows": result.rows,
            "total_rows": result.total_rows,
            "returned_rows": result.returned_rows,
            "truncated": result.truncated,
        }

        prompt = json.dumps(
            payload,
            ensure_ascii=False,
            default=str,
        )

        # Limitation du volume transmis au LLM

        if len(prompt) > MAX_PAYLOAD_CHARS:
            raise ValueError(
                "Les résultats sont trop volumineux "
                "pour être transmis au LLM."
            )

        # Génération de la réponse métier

        return self.llm.generate_structured(
            prompt=prompt,
            system_instruction=RESPONSE_GENERATION_PROMPT,
            response_schema=BusinessAnswer,
        )