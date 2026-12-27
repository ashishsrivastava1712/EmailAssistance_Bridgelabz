from fastapi import APIRouter
from exceptions import AppError, EmailDeliveryError
from models.schemas import EmailInput, EmailResponse, HumanReviewDecision
from services.email_service import EmailService

router = APIRouter()
email_service = EmailService()


@router.get("/health")
def health_check() -> dict[str, str]:
    """Return service health status for readiness/liveness probes."""
    return {"status": "healthy"}


@router.get("/api/v1/usage")
def get_usage_stats() -> dict[str, object]:
    """Return current 50k token budget usage and LLM API rate-limit status."""
    return {
        "tokens": email_service.token_limiter.snapshot(),
        "rate_limit": {
            "max_calls": email_service.rate_limiter.max_calls,
            "window_seconds": email_service.rate_limiter.window_seconds,
            "remaining_calls": email_service.rate_limiter.remaining_calls(),
        },
    }


@router.post("/api/v1/emails/process", response_model=EmailResponse)
def process_email_endpoint(payload: EmailInput) -> EmailResponse:
    """Run guardrails, email analysis, and reply drafting on a submitted `EmailInput`."""
    return email_service.process_email(payload)


@router.post("/api/v1/emails/poll")
def poll_and_process_emails(limit: int = 5) -> dict[str, object]:
    """Fetch unread IMAP emails and generate draft replies for HITL review.

    Does not send emails automatically; drafts are returned for human review.
    """
    try:
        processed = email_service.poll_and_process(limit=limit)
    except AppError:
        raise
    except Exception as exc:
        raise EmailDeliveryError(f"IMAP poll failed: {exc}") from exc

    return {"count": len(processed), "items": processed}


@router.post("/api/v1/emails/review")
def submit_human_review(decision: HumanReviewDecision) -> dict[str, object]:
    """Record a Human-in-the-Loop decision (`approved`, `edited`, or `rejected`).

    If approved or edited and `recipient_email` is provided, sends the reply via SMTP.
    """
    try:
        return email_service.submit_review(decision)
    except AppError:
        raise
    except Exception as exc:
        raise EmailDeliveryError(f"SMTP send failed: {exc}") from exc


@router.get("/api/v1/sessions/{session_id}/history")
def get_session_history(session_id: str) -> dict[str, object]:
    """Return stored multi-turn messages for a given `session_id`."""
    messages = email_service.session_memory.get_messages(session_id)
    return {
        "session_id": session_id,
        "count": len(messages),
        "messages": [{"type": msg.type, "content": msg.content} for msg in messages],
    }


@router.delete("/api/v1/sessions/{session_id}")
def clear_session_history(session_id: str) -> dict[str, str]:
    """Clear stored multi-turn conversation history for `session_id`."""
    email_service.session_memory.clear_session(session_id)
    return {"status": "cleared", "session_id": session_id}
