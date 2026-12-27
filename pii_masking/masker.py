from dataclasses import dataclass, field
import re
from models.schemas import EmailInput

_PII_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "SECRET",
        re.compile(
            r"\b(?:sk-[A-Za-z0-9]{16,}|gsk_[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z\-_]{20,})\b"
            r"|\b[Bb][Ee][Aa][Rr][Ee][Rr]\s+[A-Za-z0-9\-._~+/]+=*"
        ),
    ),
    (
        "EMAIL",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    ),
    (
        "CARD",
        re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
    ),
    (
        "SSN",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    ),
    (
        "PHONE",
        re.compile(
            r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?!\w)"
        ),
    ),
    (
        "IP",
        re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    ),
]


@dataclass
class PIIMasker:
    """Masks sensitive PII in text and emails before LLM processing or logging."""

    enabled: bool = True
    _patterns: list[tuple[str, re.Pattern[str]]] = field(
        default_factory=lambda: _PII_PATTERNS, init=False, repr=False
    )

    def mask_with_mapping(self, text: str) -> tuple[str, dict[str, str]]:
        """Replace detected PII in `text` with numbered placeholders and return `(masked, mapping)`."""
        if not self.enabled or not text:
            return text, {}

        masked = text
        mapping: dict[str, str] = {}
        counters: dict[str, int] = {}

        for label, pattern in self._patterns:
            def _replace(match: re.Match[str], lbl: str = label) -> str:
                original = match.group(0)
                counters[lbl] = counters.get(lbl, 0) + 1
                placeholder = f"[{lbl}_{counters[lbl]}]"
                mapping[placeholder] = original
                return placeholder

            masked = pattern.sub(_replace, masked)

        return masked, mapping

    def mask_text(self, text: str) -> str:
        """Return `text` with all detected PII replaced by placeholders."""
        masked, _ = self.mask_with_mapping(text)
        return masked

    def mask_email(self, email: EmailInput) -> EmailInput:
        """Return a copy of `EmailInput` with PII masked in `subject` and `body`.

        Preserves `sender_email` and `message_id` for downstream SMTP reply delivery.
        """
        if not self.enabled:
            return email

        return EmailInput(
            sender_name=self.mask_text(email.sender_name),
            subject=self.mask_text(email.subject),
            body=self.mask_text(email.body),
            sender_email=email.sender_email,
            message_id=email.message_id,
        ) 