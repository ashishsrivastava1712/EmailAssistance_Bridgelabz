import json
from types import SimpleNamespace
from fastapi.testclient import TestClient
from langchain_core.runnables import RunnableLambda
import pytest

from app.main import app
from middleware import (
    AlwaysHumanInTheLoopMiddleware,
    LLMRateLimiter,
    RateLimitExceededError,
)
from models.schemas import EmailInput
from services.email_service import EmailService
from token_limiter import DEFAULT_TOKEN_LIMIT, TokenLimiter, TokenLimitExceededError


def test_always_human_in_the_loop_no_threshold() -> None:
    """Even low-urgency positive general emails must have `needs_human_review=True`."""
    responses = iter(
        [
            json.dumps(
                {
                    "category": "general",
                    "sentiment": "positive",
                    "urgency": "low",
                    "summary": "Customer thanked the team.",
                    "key_details": [],
                }
            ),
            json.dumps(
                {
                    "subject": "Re: Thank you!",
                    "body": "Hi Rahul, thank you for the kind words!",
                    "needs_human_review": False,
                }
            ),
        ]
    )
    fake_llm = RunnableLambda(lambda _: SimpleNamespace(content=next(responses)))
    service = EmailService(llm=fake_llm, hitl_middleware=AlwaysHumanInTheLoopMiddleware())

    result = service.process_email(
        EmailInput(sender_name="Rahul", subject="Thank you!", body="Great support team.")
    )
    assert result.reply.needs_human_review is True


def test_llm_rate_limiter_enforces_hit_limit_and_recovers() -> None:
    now = [100.0]
    limiter = LLMRateLimiter(max_calls=2, window_seconds=60.0, clock=lambda: now[0])

    limiter.check_and_record()
    limiter.check_and_record()
    assert limiter.remaining_calls() == 0

    with pytest.raises(RateLimitExceededError, match="rate limit exceeded"):
        limiter.check_and_record()

    now[0] += 61.0
    assert limiter.remaining_calls() == 2
    limiter.check_and_record()


def test_retry_limit_and_fallback_llm() -> None:
    primary_calls = 0

    def failing_primary(_: object) -> object:
        nonlocal primary_calls
        primary_calls += 1
        raise RuntimeError("Primary API unavailable")

    fallback_responses = iter(
        [
            json.dumps(
                {
                    "category": "general",
                    "sentiment": "neutral",
                    "urgency": "low",
                    "summary": "General question.",
                    "key_details": [],
                }
            ),
            json.dumps(
                {
                    "subject": "Re: Question",
                    "body": "Hi Sam, thanks for reaching out.",
                    "needs_human_review": False,
                }
            ),
        ]
    )
    fallback_llm = RunnableLambda(lambda _: SimpleNamespace(content=next(fallback_responses)))

    service = EmailService(
        llm=RunnableLambda(failing_primary),
        fallback_llm=fallback_llm,
        max_retries=2,
        backoff_seconds=0.0,
    )
    result = service.process_email(
        EmailInput(sender_name="Sam", subject="Question", body="How does billing work?")
    )

    # First chain (analysis) tries primary 1 + 2 retries = 3 times, then falls back.
    # Second chain (reply) also tries primary 3 times, then falls back.
    assert primary_calls == 6
    assert result.analysis.category == "general"
    assert result.reply.needs_human_review is True


def test_token_limiter_defaults_to_500k_and_blocks_over_budget() -> None:
    limiter = TokenLimiter()
    assert limiter.max_tokens == 500_000
    assert DEFAULT_TOKEN_LIMIT == 500_000

    limiter.record_usage(input_tokens=300_000, output_tokens=199_900)
    assert limiter.remaining_tokens == 100

    with pytest.raises(TokenLimitExceededError, match="exceed remaining budget"):
        limiter.check_budget(estimated_input_tokens=200)


def test_fastapi_usage_endpoint() -> None:
    client = TestClient(app)
    resp = client.get("/api/v1/usage")
    assert resp.status_code == 200
    data = resp.json()
    assert data["tokens"]["max_tokens"] == 500_000
    assert "remaining_calls" in data["rate_limit"]

