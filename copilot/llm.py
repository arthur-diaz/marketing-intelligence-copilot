import logging
import os
import random

from collections import Counter, deque
from pathlib import Path
from threading import Lock
from time import monotonic, perf_counter, sleep
from typing import TypeVar

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import BaseModel


T = TypeVar("T", bound=BaseModel)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")

logger = logging.getLogger(__name__)


class RateLimiter:

    def __init__(
        self,
        max_requests: int = 12,
        period_seconds: float = 60,
    ):

        if max_requests <= 0 or period_seconds <= 0:
            raise ValueError("Paramètres de débit invalides.")

        self.max_requests = max_requests
        self.period_seconds = period_seconds

        self.requests = deque()
        self.lock = Lock()

    def acquire(self):

        while True:

            with self.lock:

                now = monotonic()

                while (
                    self.requests
                    and now - self.requests[0]
                    >= self.period_seconds
                ):

                    self.requests.popleft()

                if len(self.requests) < self.max_requests:

                    self.requests.append(now)

                    return

                wait_seconds = (
                    self.period_seconds
                    - (now - self.requests[0])
                    + 0.1
                )

            logger.info(
                "Rate limiting : attente de %.2f secondes",
                wait_seconds,
            )

            sleep(wait_seconds)


RATE_LIMITER = RateLimiter(
    max_requests=12,
    period_seconds=60,
)


class GeminiClient:

    def __init__(self):

        api_key = os.getenv("GEMINI_API_KEY")

        self.model_name = os.getenv(
            "GEMINI_MODEL",
            "gemini-3.1-flash-lite",
        )

        if not api_key:

            raise ValueError(
                "La variable GEMINI_API_KEY est absente."
            )

        self.max_attempts = 3

        self.metrics_lock = Lock()

        self.metrics = Counter({
            "llm_attempts": 0,
            "llm_successful_calls": 0,
            "llm_failed_attempts": 0,
            "llm_retries": 0,
            "llm_usage_reports": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "thinking_tokens": 0,
            "total_tokens": 0,
            "llm_api_seconds": 0.0,
            "rate_limit_wait_seconds": 0.0,
            "retry_wait_seconds": 0.0,
        })

        self.client = genai.Client(
            api_key=api_key,
            vertexai=False,
            http_options=types.HttpOptions(
                timeout=90_000,
                retry_options=types.HttpRetryOptions(
                    attempts=1,
                ),
            ),
        )

    def _record_metrics(self, **values):

        with self.metrics_lock:

            self.metrics.update(values)

    def usage_snapshot(self):

        with self.metrics_lock:

            return dict(self.metrics)

    def generate_structured(
        self,
        prompt: str,
        system_instruction: str,
        response_schema: type[T],
    ) -> T:

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_schema=response_schema,
            max_output_tokens=4096,
            thinking_config=types.ThinkingConfig(
                thinking_level="low",
            ),
            automatic_function_calling=(
                types.AutomaticFunctionCallingConfig(
                    disable=True,
                )
            ),
        )

        for attempt in range(1, self.max_attempts + 1):

            wait_start = perf_counter()

            RATE_LIMITER.acquire()

            self._record_metrics(
                rate_limit_wait_seconds=(
                    perf_counter() - wait_start
                ),
                llm_attempts=1,
                llm_retries=int(attempt > 1),
            )

            start = perf_counter()

            try:

                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=config,
                )

            except errors.APIError as exc:

                self._record_metrics(
                    llm_failed_attempts=1,
                    llm_api_seconds=(
                        perf_counter() - start
                    ),
                )

                message = str(exc).lower()

                is_minute_quota = (
                    exc.code == 429
                    and (
                        "per minute" in message
                        or "perminute" in message
                    )
                )

                retryable = (
                    is_minute_quota
                    or exc.code in {500, 502, 503, 504}
                )

                if (
                    not retryable
                    or attempt == self.max_attempts
                ):

                    logger.error(
                        "Échec Gemini : HTTP %s, tentative %s/%s",
                        exc.code,
                        attempt,
                        self.max_attempts,
                    )

                    raise

                if is_minute_quota:

                    wait_seconds = (
                        60 + random.uniform(0, 1)
                    )

                else:

                    wait_seconds = (
                        2 ** attempt
                        + random.uniform(0, 1)
                    )

                logger.warning(
                    "Gemini HTTP %s — "
                    "tentative %s/%s — "
                    "nouvel appel dans %.2f secondes",
                    exc.code,
                    attempt,
                    self.max_attempts,
                    wait_seconds,
                )

                wait_start = perf_counter()

                sleep(wait_seconds)

                self._record_metrics(
                    retry_wait_seconds=(
                        perf_counter() - wait_start
                    )
                )

                continue

            except Exception:

                self._record_metrics(
                    llm_failed_attempts=1,
                    llm_api_seconds=(
                        perf_counter() - start
                    ),
                )

                raise

            latency = perf_counter() - start

            self._record_metrics(
                llm_successful_calls=1,
                llm_api_seconds=latency,
            )

            usage = response.usage_metadata

            if usage is not None:

                input_tokens = (
                    usage.prompt_token_count or 0
                )

                output_tokens = (
                    usage.candidates_token_count or 0
                )

                thinking_tokens = (
                    getattr(
                        usage,
                        "thoughts_token_count",
                        None,
                    ) or 0
                )

                total_tokens = (
                    usage.total_token_count or 0
                )

                self._record_metrics(
                    llm_usage_reports=int(
                        usage.total_token_count is not None
                    ),
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    thinking_tokens=thinking_tokens,
                    total_tokens=total_tokens,
                )

                logger.info(
                    "Gemini | model=%s | "
                    "latency=%.2fs | "
                    "input_tokens=%s | "
                    "output_tokens=%s | "
                    "thinking_tokens=%s | "
                    "total_tokens=%s",
                    self.model_name,
                    latency,
                    input_tokens,
                    output_tokens,
                    thinking_tokens,
                    total_tokens,
                )

            if not response.text:

                raise ValueError(
                    "Gemini a retourné une réponse vide."
                )

            return response_schema.model_validate_json(
                response.text
            )

        raise RuntimeError(
            "La génération Gemini a échoué."
        )