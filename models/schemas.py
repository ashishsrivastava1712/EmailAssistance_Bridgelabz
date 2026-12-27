from typing import Literal, Optional
from pydantic import BaseModel, Field


class EmailInput(BaseModel):
    """Incoming customer email payload from CLI, FastAPI, or IMAP polling.

    Optional `sender_email` and `message_id` are populated for live emails so
    approved replies can be sent and threaded back to the sender via SMTP.
    """
    sender_name: str = Field(..., min_length=1)
    subject: str = Field(..., min_length=1)
    body: str = Field(..., min_length=1)
    sender_email: Optional[str] = None
    message_id: Optional[str] = None
    session_id: Optional[str] = None


class EmailAnalysis(BaseModel):
    """Structured output from Step 1 (Email Analysis LLM chain).

    Captures category, sentiment, urgency, a brief summary, and extracted key details
    used to guide reply drafting and Human-in-the-Loop escalation.
    """
    category: Literal["billing", "technical", "refund", "feature_request", "general"]
    sentiment: Literal["positive", "neutral", "negative"]
    urgency: Literal["low", "medium", "high"]
    summary: str = Field(..., min_length=1)
    key_details: list[str] = Field(default_factory=list)


class ReplyDraft(BaseModel):
    """Structured output from Step 2 (Reply Generation LLM chain).

    Holds the drafted subject, body, and `needs_human_review` flag (which output
    guardrails may escalate based on risk or policy rules).
    """
    subject: str = Field(..., min_length=1)
    body: str = Field(..., min_length=1)
    needs_human_review: bool


class EmailResponse(BaseModel):
    """Combined validated response returned by `process_email()`, CLI, and FastAPI.

    Bundles the `EmailAnalysis` metadata with the guardrail-checked `ReplyDraft`.
    """
    analysis: EmailAnalysis
    reply: ReplyDraft


class HumanReviewDecision(BaseModel):
    """Human-in-the-Loop review decision replacing automated LLM-as-a-Judge evals.

    Records whether the draft was approved, edited, or rejected, along with optional
    `recipient_email` and `in_reply_to` for sending the final reply via SMTP.
    """
    decision: Literal["approved", "edited", "rejected"]
    final_subject: Optional[str] = None
    final_body: Optional[str] = None
    reviewer_notes: Optional[str] = None
    recipient_email: Optional[str] = None
    in_reply_to: Optional[str] = None
    session_id: Optional[str] = None
