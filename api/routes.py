from fastapi import APIRouter, HTTPException
from models.schemas import EmailInput, EmailResponse, HumanReviewDecision
from utils.email_client import fetch_unread_emails, send_email_smtp
from workflows.chains import process_email

router = APIRouter()


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "healthy"}


@router.post("/api/v1/emails/process", response_model=EmailResponse)
def process_email_endpoint(payload: EmailInput) -> EmailResponse:
    try:
        return process_email(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/v1/emails/poll")
def poll_and_process_emails(limit: int = 5) -> dict[str, object]:
    """Fetch unread IMAP emails and generate draft replies for HITL review."""
    try:
        unread = fetch_unread_emails(limit=limit)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    processed = []
    for item in unread:
        result = process_email(item)
        processed.append({"email": item.model_dump(), "response": result.model_dump()})
    return {"count": len(processed), "items": processed}


@router.post("/api/v1/emails/review")
def submit_human_review(decision: HumanReviewDecision) -> dict[str, object]:
    """Record Human-in-the-Loop approval, edit, or rejection; send via SMTP if recipient_email is set."""
    if decision.decision in ("approved", "edited") and decision.recipient_email:
        try:
            send_email_smtp(
                to_email=decision.recipient_email,
                subject=decision.final_subject or "Re: Your Support Request",
                body=decision.final_body or "",
                in_reply_to=decision.in_reply_to,
            )
            return {"status": "sent", "review": decision.model_dump()}
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"SMTP send failed: {exc}") from exc

    return {"status": "recorded", "review": decision.model_dump()}
