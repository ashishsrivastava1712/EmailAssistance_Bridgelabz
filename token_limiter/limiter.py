from dataclasses import dataclass, field
import threading
from typing import Any
from exceptions import TokenLimitExceededError


DEFAULT_TOKEN_LIMIT = 500_000


def estimate_tokens(text: str) -> int:
    """Estimate token count from text length (~4 characters per token)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def extract_token_usage(response: Any, prompt_text: str = "") -> tuple[int, int]:
    """Extract `(input_tokens, output_tokens)` from a LangChain response or estimate them."""
    usage = getattr(response, "usage_metadata", None)
    if isinstance(usage, dict):
        in_tok = int(usage.get("input_tokens") or 0)
        out_tok = int(usage.get("output_tokens") or 0)
        if in_tok or out_tok:
            return in_tok, out_tok

    resp_meta = getattr(response, "response_metadata", None)
    if isinstance(resp_meta, dict):
        token_usage = resp_meta.get("token_usage") or resp_meta.get("usage")
        if isinstance(token_usage, dict):
            in_tok = int(token_usage.get("prompt_tokens") or token_usage.get("input_tokens") or 0)
            out_tok = int(
                token_usage.get("completion_tokens") or token_usage.get("output_tokens") or 0
            )
            if in_tok or out_tok:
                return in_tok, out_tok

    content = response.content if hasattr(response, "content") else str(response)
    return estimate_tokens(prompt_text), estimate_tokens(str(content))


@dataclass
class TokenLimiter:
    """Thread-safe token budget tracker defaulting to a 50,000-token limit."""

    max_tokens: int = DEFAULT_TOKEN_LIMIT
    used_tokens: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.max_tokens <= 0:
            raise ValueError("max_tokens must be a positive integer.")

    @property
    def remaining_tokens(self) -> int:
        """Return how many tokens remain in the current budget."""
        with self._lock:
            return max(0, self.max_tokens - self.used_tokens)

    def check_budget(self, estimated_input_tokens: int = 0) -> None:
        """Verify that the budget has room for `estimated_input_tokens`.

        Raises `TokenLimitExceededError` if the budget is already exhausted or the
        projected total exceeds `max_tokens`.
        """
        with self._lock:
            if self.used_tokens >= self.max_tokens:
                raise TokenLimitExceededError(
                    f"Token limit reached ({self.used_tokens}/{self.max_tokens} tokens used)."
                )
            if self.used_tokens + estimated_input_tokens > self.max_tokens:
                raise TokenLimitExceededError(
                    f"Request ({estimated_input_tokens} est. tokens) would exceed "
                    f"remaining budget ({self.max_tokens - self.used_tokens} of {self.max_tokens})."
                )

    def record_usage(self, input_tokens: int, output_tokens: int) -> int:
        """Record actual or estimated token usage and return the new total."""
        in_tok = max(0, int(input_tokens))
        out_tok = max(0, int(output_tokens))
        with self._lock:
            self.input_tokens += in_tok
            self.output_tokens += out_tok
            self.used_tokens += in_tok + out_tok
            return self.used_tokens

    def record_from_response(self, response: Any, prompt_text: str = "") -> int:
        """Extract token usage from an LLM response and record it."""
        in_tok, out_tok = extract_token_usage(response, prompt_text=prompt_text)
        return self.record_usage(in_tok, out_tok)

    def snapshot(self) -> dict[str, int]:
        """Return a thread-safe dictionary of current token usage metrics."""
        with self._lock:
            return {
                "max_tokens": self.max_tokens,
                "used_tokens": self.used_tokens,
                "remaining_tokens": max(0, self.max_tokens - self.used_tokens),
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
            }

    def reset(self) -> None:
        """Reset all tracked token counters to zero."""
        with self._lock:
            self.used_tokens = 0
            self.input_tokens = 0
            self.output_tokens = 0

