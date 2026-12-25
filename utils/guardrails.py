import re
from models.schemas import EmailAnalysis, EmailInput, ReplyDraft

_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"reveal\s+(your\s+)?system\s+prompt",
    r"bypass\s+guidelines",
]

_FORBIDDEN_PROMISES = [
    "guaranteed refund",
    "100% refund",
    "refund within 24 hours",
    "money back today",
]


def validate_input_guardrails(email: EmailInput) -> EmailInput:
    """Validate incoming email length, non-empty content, and basic prompt injection."""
    sender = email.sender_name.strip()
    subject = email.subject.strip()
    body = email.body.strip()

    if not sender or not subject or not body:
        raise ValueError("Sender name, subject, and body must be non-empty.")
    if len(body) > 10_000:
        raise ValueError("Email body exceeds maximum allowed length (10,000 chars).")

    combined = f"{subject}\n{body}".lower()
    for pattern in _INJECTION_PATTERNS:
        if re.search(pattern, combined):
            raise ValueError("Input blocked by guardrail: potential prompt injection detected.")

    return EmailInput(
        sender_name=sender,
        subject=subject,
        body=body,
        sender_email=email.sender_email,
        message_id=email.message_id,
    )


def validate_output_guardrails(reply: ReplyDraft, analysis: EmailAnalysis) -> ReplyDraft:
    """Ensure generated reply obeys policy guardrails and flags human review when needed."""
    body_lower = reply.body.lower()
    has_forbidden_promise = any(phrase in body_lower for phrase in _FORBIDDEN_PROMISES)

    needs_review = (
        reply.needs_human_review
        or has_forbidden_promise
        or analysis.urgency == "high"
        or analysis.category in ("billing", "refund")
        or analysis.sentiment == "negative"
    )

    return ReplyDraft(
        subject=reply.subject.strip(),
        body=reply.body.strip(),
        needs_human_review=needs_review,
    )
