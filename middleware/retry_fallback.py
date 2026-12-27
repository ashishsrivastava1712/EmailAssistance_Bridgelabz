from dataclasses import dataclass
import time
from typing import Any, Callable
from langchain_core.exceptions import OutputParserException
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, ValidationError
from exceptions import (
    LLMProviderError,
    LLMValidationError,
    RateLimitExceededError,
    TokenLimitExceededError,
)
from middleware.rate_limiter import LLMRateLimiter
from observability.tracing import log_step
from token_limiter.limiter import TokenLimiter


@dataclass
class RetryFallbackMiddleware:
    """Middleware managing LLM retry limits, backoff, rate/token limits, and fallback LLM.

    - Enforces `token_limiter` (50k budget by default) and `rate_limiter` (API hit limit)
      before every LLM invocation.
    - Retries up to `max_retries` times on validation errors (with `error_feedback`) or
      transient API errors (with `backoff_seconds` delay).
    - If all attempts on the primary LLM fail and a `fallback_llm` is provided, invokes
      the fallback LLM once before raising.
    """

    max_retries: int = 1
    backoff_seconds: float = 0.0
    token_limiter: TokenLimiter | None = None
    rate_limiter: LLMRateLimiter | None = None
    sleep_fn: Callable[[float], None] = time.sleep

    def __post_init__(self) -> None:
        if self.max_retries < 0:
            raise ValueError("max_retries must be >= 0.")
        if self.backoff_seconds < 0:
            raise ValueError("backoff_seconds must be >= 0.")

    def _invoke_single(
        self,
        step_name: str,
        prompt: ChatPromptTemplate,
        llm: Any,
        parser: PydanticOutputParser[Any],
        inputs: dict[str, Any],
        config: dict[str, Any],
        error_feedback: str,
        attempt: int,
    ) -> BaseModel:
        payload = {**inputs, "error_feedback": error_feedback}
        rendered_prompt = prompt.format(**payload)

        if self.token_limiter is not None:
            from token_limiter.limiter import estimate_tokens

            self.token_limiter.check_budget(estimate_tokens(rendered_prompt))

        if self.rate_limiter is not None:
            self.rate_limiter.check_and_record()

        start = time.perf_counter()
        chain = prompt | llm
        response = chain.invoke(payload, config=config)

        if self.token_limiter is not None:
            self.token_limiter.record_from_response(response, prompt_text=rendered_prompt)

        raw_text = response.content if hasattr(response, "content") else str(response)
        parsed = parser.parse(raw_text)
        log_step(step_name, start, attempt=attempt, status="ok")
        return parsed

    def execute(
        self,
        step_name: str,
        prompt: ChatPromptTemplate,
        primary_llm: Any,
        parser: PydanticOutputParser[Any],
        inputs: dict[str, Any],
        config: dict[str, Any] | None = None,
        fallback_llm: Any = None,
    ) -> Any:
        """Run `prompt | primary_llm` with retries, rate/token limits, and optional fallback."""
        invoke_config = config or {}
        last_error: Exception | None = None
        last_was_validation = False
        total_attempts = 1 + self.max_retries

        for attempt in range(1, total_attempts + 1):
            feedback = (
                ""
                if not last_was_validation
                else f"\nYour previous output failed validation with error:\n{last_error}\n"
                "Return ONLY valid JSON matching the required schema."
            )
            try:
                return self._invoke_single(
                    step_name=step_name,
                    prompt=prompt,
                    llm=primary_llm,
                    parser=parser,
                    inputs=inputs,
                    config=invoke_config,
                    error_feedback=feedback,
                    attempt=attempt,
                )
            except (TokenLimitExceededError, RateLimitExceededError):
                raise
            except (OutputParserException, ValidationError) as exc:
                last_error = exc
                last_was_validation = True
                log_step(step_name, time.perf_counter(), attempt=attempt, status="validation_error")
            except Exception as exc:
                last_error = exc
                last_was_validation = False
                log_step(step_name, time.perf_counter(), attempt=attempt, status="api_error")
                if attempt < total_attempts and self.backoff_seconds > 0:
                    self.sleep_fn(self.backoff_seconds * attempt)

        if fallback_llm is not None:
            feedback = (
                ""
                if not last_was_validation
                else f"\nPrevious model failed validation with error:\n{last_error}\n"
                "Return ONLY valid JSON matching the required schema."
            )
            try:
                return self._invoke_single(
                    step_name=f"{step_name}_fallback",
                    prompt=prompt,
                    llm=fallback_llm,
                    parser=parser,
                    inputs=inputs,
                    config=invoke_config,
                    error_feedback=feedback,
                    attempt=1,
                )
            except (TokenLimitExceededError, RateLimitExceededError):
                raise
            except Exception as fallback_exc:
                last_error = fallback_exc

        if last_was_validation:
            raise LLMValidationError(f"{step_name} failed validation after retry: {last_error}")
        raise LLMProviderError(f"{step_name} failed after {total_attempts} attempt(s): {last_error}")

