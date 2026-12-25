from typing import Literal, Optional
from pydantic import BaseModel, Field


class EmailInput(BaseModel):
    """Incoming customer email payload."""
    sender_name: str = Field(..., min_length=1)
    subject: str = Field(..., min_length=1)
    body: str = Field(..., min_length=1)
    sender_email: Optional[str] = None
    message_id: Optional[str] = None


class EmailAnalysis(BaseModel):
    """Structured output from the Email Analysis LLM step."""
    category: Literal["billing", "technical", "refund", "feature_request", "general"]
    sentiment: Literal["positive", "neutral", "negative"]
    urgency: Literal["low", "medium", "high"]
    summary: str = Field(..., min_length=1)
    key_details: list[str] = Field(default_factory=list)


class ReplyDraft(BaseModel):
    """Structured output from the Reply Generation LLM step."""
    subject: str = Field(..., min_length=1)
    body: str = Field(..., min_length=1)
    needs_human_review: bool


class EmailResponse(BaseModel):
    """Combined validated response returned by CLI and FastAPI."""
    analysis: EmailAnalysis
    reply: ReplyDraft


class HumanReviewDecision(BaseModel):
    """Human-in-the-Loop review decision replacing automated LLM-as-a-Judge evals."""
    decision: Literal["approved", "edited", "rejected"]
    final_subject: Optional[str] = None
    final_body: Optional[str] = None
    reviewer_notes: Optional[str] = None
    recipient_email: Optional[str] = None
    in_reply_to: Optional[str] = None
