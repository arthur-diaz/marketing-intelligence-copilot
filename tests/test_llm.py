from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from google.genai import errors
from pydantic import BaseModel

import copilot.llm as llm_module

from copilot.llm import GeminiClient, RateLimiter


class SampleAnswer(BaseModel):

    answer: str


def make_response():

    return SimpleNamespace(
        text='{"answer": "Réponse de test"}',
        usage_metadata=SimpleNamespace(
            prompt_token_count=100,
            candidates_token_count=20,
            thoughts_token_count=5,
            total_token_count=125,
        ),
    )


def make_error(code, message):

    return errors.APIError(
        code,
        {
            "error": {
                "code": code,
                "message": message,
            }
        },
    )


@pytest.fixture
def mocked_client(monkeypatch):

    generate_content = Mock()

    fake_client = SimpleNamespace(
        models=SimpleNamespace(
            generate_content=generate_content
        )
    )

    monkeypatch.setenv(
        "GEMINI_API_KEY",
        "fake-api-key",
    )

    monkeypatch.setattr(
        llm_module.genai,
        "Client",
        lambda **kwargs: fake_client,
    )

    monkeypatch.setattr(
        llm_module,
        "RATE_LIMITER",
        SimpleNamespace(acquire=Mock()),
    )

    sleep_mock = Mock()

    monkeypatch.setattr(
        llm_module,
        "sleep",
        sleep_mock,
    )

    return (
        GeminiClient(),
        generate_content,
        sleep_mock,
    )


def generate(client):

    return client.generate_structured(
        prompt="Question de test",
        system_instruction="Instruction de test",
        response_schema=SampleAnswer,
    )


def test_successful_generation(mocked_client):

    client, api_mock, _ = mocked_client

    api_mock.return_value = make_response()

    result = generate(client)

    assert result.answer == "Réponse de test"

    metrics = client.usage_snapshot()

    assert metrics["llm_attempts"] == 1
    assert metrics["llm_successful_calls"] == 1
    assert metrics["llm_failed_attempts"] == 0
    assert metrics["llm_retries"] == 0
    assert metrics["input_tokens"] == 100
    assert metrics["output_tokens"] == 20
    assert metrics["thinking_tokens"] == 5
    assert metrics["total_tokens"] == 125

    assert api_mock.call_count == 1


@pytest.mark.parametrize(
    "code,message",
    [
        (500, "Internal server error"),
        (502, "Bad gateway"),
        (503, "Service unavailable"),
        (504, "Deadline exceeded"),
        (429, "Requests per minute limit exceeded"),
    ],
)
def test_retry_on_temporary_error(
    mocked_client,
    code,
    message,
):

    client, api_mock, sleep_mock = mocked_client

    api_mock.side_effect = [
        make_error(code, message),
        make_response(),
    ]

    result = generate(client)

    assert result.answer == "Réponse de test"

    metrics = client.usage_snapshot()

    assert metrics["llm_attempts"] == 2
    assert metrics["llm_successful_calls"] == 1
    assert metrics["llm_failed_attempts"] == 1
    assert metrics["llm_retries"] == 1
    assert api_mock.call_count == 2
    assert sleep_mock.call_count == 1


@pytest.mark.parametrize(
    "code,message",
    [
        (400, "Invalid argument"),
        (401, "Unauthenticated"),
        (403, "Permission denied"),
        (429, "Requests per day limit exceeded"),
    ],
)
def test_no_retry_on_permanent_error(
    mocked_client,
    code,
    message,
):

    client, api_mock, sleep_mock = mocked_client

    api_mock.side_effect = make_error(
        code,
        message,
    )

    with pytest.raises(errors.APIError):

        generate(client)

    metrics = client.usage_snapshot()

    assert metrics["llm_attempts"] == 1
    assert metrics["llm_failed_attempts"] == 1
    assert metrics["llm_retries"] == 0
    assert api_mock.call_count == 1
    assert sleep_mock.call_count == 0


def test_maximum_retry_attempts(mocked_client):

    client, api_mock, sleep_mock = mocked_client

    api_mock.side_effect = make_error(
        503,
        "Service unavailable",
    )

    with pytest.raises(errors.APIError):

        generate(client)

    metrics = client.usage_snapshot()

    assert metrics["llm_attempts"] == 3
    assert metrics["llm_failed_attempts"] == 3
    assert metrics["llm_retries"] == 2
    assert api_mock.call_count == 3
    assert sleep_mock.call_count == 2


def test_empty_response(mocked_client):

    client, api_mock, _ = mocked_client

    api_mock.return_value = SimpleNamespace(
        text=None,
        usage_metadata=None,
    )

    with pytest.raises(
        ValueError,
        match="réponse vide",
    ):

        generate(client)


def test_rate_limiter(monkeypatch):

    clock = {"now": 0.0}

    waits = []

    def fake_monotonic():

        return clock["now"]

    def fake_sleep(seconds):

        waits.append(seconds)

        clock["now"] += seconds

    monkeypatch.setattr(
        llm_module,
        "monotonic",
        fake_monotonic,
    )

    monkeypatch.setattr(
        llm_module,
        "sleep",
        fake_sleep,
    )

    limiter = RateLimiter(
        max_requests=12,
        period_seconds=60,
    )

    for _ in range(12):

        limiter.acquire()

    assert len(waits) == 0

    limiter.acquire()

    assert len(waits) == 1

    assert waits[0] == pytest.approx(60.1)

    assert len(limiter.requests) == 1