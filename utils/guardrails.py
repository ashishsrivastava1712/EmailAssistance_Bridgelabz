import re
from exceptions import GuardrailError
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
    """Validate incoming email fields, length, and prompt-injection safety.

    Rejects empty fields, bodies over 10,000 characters, or known injection phrases,
    and preserves `sender_email` and `message_id` for downstream SMTP replies.
    """
    sender = email.sender_name.strip()
    subject = email.subject.strip()
    body = email.body.strip()

    if not sender or not subject or not body:
        raise GuardrailError("Sender name, subject, and body must be non-empty.")
    if len(body) > 10_000:
        raise GuardrailError("Email body exceeds maximum allowed length (10,000 chars).")

    combined = f"{subject}\n{body}".lower()
    for pattern in _INJECTION_PATTERNS:
        if re.search(pattern, combined):
            raise GuardrailError("Input blocked by guardrail: potential prompt injection detected.")

    return EmailInput(
        sender_name=sender,
        subject=subject,
        body=body,
        sender_email=email.sender_email,
        message_id=email.message_id,
        session_id=email.session_id,
    )


def validate_output_guardrails(reply: ReplyDraft, analysis: EmailAnalysis) -> ReplyDraft:
    """Check the drafted reply against policy rules and escalate to human review when needed.

    Flags `needs_human_review = True` if forbidden refund promises appear, or when the email
    has high urgency, negative sentiment, or belongs to `billing`/`refund`.
    """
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
