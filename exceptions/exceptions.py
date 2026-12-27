class AppError(Exception):
    """Base application exception carrying HTTP status and structured error code."""

    status_code: int = 500
    error_code: str = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
    ) -> None:
        super().__init__(message)
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code


class GuardrailError(AppError, ValueError):
    """Raised when input or output guardrails block a request."""

    status_code = 422
    error_code = "guardrail_violation"


class LLMValidationError(AppError, ValueError):
    """Raised when LLM structured output fails schema validation after retries."""

    status_code = 422
    error_code = "llm_validation_error"


class TokenLimitExceededError(AppError, RuntimeError):
    """Raised when an LLM request would exceed the configured 50k token budget."""

    status_code = 429
    error_code = "token_limit_exceeded"


class RateLimitExceededError(AppError, RuntimeError):
    """Raised when the number of LLM API hits exceeds the configured rate limit."""

    status_code = 429
    error_code = "rate_limit_exceeded"


class LLMProviderError(AppError, RuntimeError):
    """Raised when primary and fallback LLM calls fail due to provider/API errors."""

    status_code = 502
    error_code = "llm_provider_error"


class EmailDeliveryError(AppError, RuntimeError):
    """Raised when IMAP fetch or SMTP delivery fails."""

    status_code = 502
    error_code = "email_delivery_error"

