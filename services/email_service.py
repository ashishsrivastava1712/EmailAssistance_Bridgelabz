from typing import Any, TypeVar
from langchain_core.messages import BaseMessage
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel
from app.config import (
    LLM_MAX_CALLS_PER_MINUTE,
    LLM_MAX_RETRIES,
    LLM_RATE_LIMIT_WINDOW_SECONDS,
    LLM_RETRY_BACKOFF_SECONDS,
    TOKEN_LIMIT,
)
from memory import EmailSessionMemory, resolve_session_id
from middleware import (
    AlwaysHumanInTheLoopMiddleware,
    LLMRateLimiter,
    RetryFallbackMiddleware,
)
from models.llm import get_fallback_llm, get_llm
from models.schemas import (
    EmailAnalysis,
    EmailInput,
    EmailResponse,
    HumanReviewDecision,
    ReplyDraft,
)
from observability.tracing import get_callbacks
from pii_masking import PIIMasker
from prompts.templates import (
    analysis_parser,
    analysis_prompt,
    reply_parser,
    reply_prompt,
)
from token_limiter import TokenLimiter
from utils.email_client import fetch_unread_emails, send_email_smtp
from utils.guardrails import validate_input_guardrails, validate_output_guardrails

T = TypeVar("T", bound=BaseModel)


class EmailService:
    """Service layer encapsulating LangChain email analysis, reply drafting, and delivery."""

    def __init__(
        self,
        llm: Any = None,
        fallback_llm: Any = None,
        token_limiter: TokenLimiter | None = None,
        rate_limiter: LLMRateLimiter | None = None,
        max_retries: int | None = None,
        backoff_seconds: float | None = None,
        hitl_middleware: AlwaysHumanInTheLoopMiddleware | None = None,
        pii_masker: PIIMasker | None = None,
        session_memory: EmailSessionMemory | None = None,
    ) -> None:
        """Initialize the service with optional LLM, fallback, and middleware components."""
        self._llm = llm
        self._fallback_llm = fallback_llm
        self.token_limiter = token_limiter or TokenLimiter(max_tokens=TOKEN_LIMIT)
        self.rate_limiter = rate_limiter or LLMRateLimiter(
            max_calls=LLM_MAX_CALLS_PER_MINUTE,
            window_seconds=LLM_RATE_LIMIT_WINDOW_SECONDS,
        )
        self.hitl_middleware = hitl_middleware or AlwaysHumanInTheLoopMiddleware()
        self.pii_masker = pii_masker or PIIMasker()
        self.session_memory = session_memory or EmailSessionMemory()
        self.retry_middleware = RetryFallbackMiddleware(
            max_retries=LLM_MAX_RETRIES if max_retries is None else max_retries,
            backoff_seconds=(
                LLM_RETRY_BACKOFF_SECONDS if backoff_seconds is None else backoff_seconds
            ),
            token_limiter=self.token_limiter,
            rate_limiter=self.rate_limiter,
        )

    def _get_llm(self) -> Any:
        return self._llm or get_llm()

    def _get_fallback_llm(self) -> Any:
        if self._fallback_llm is not None:
            return self._fallback_llm
        if self._llm is None:
            return get_fallback_llm()
        return None

    def _invoke(
        self,
        step_name: str,
        prompt: ChatPromptTemplate,
        parser: PydanticOutputParser[T],
        inputs: dict[str, Any],
    ) -> T:
        callbacks = get_callbacks()
        config = {"callbacks": callbacks} if callbacks else {}
        return self.retry_middleware.execute(
            step_name=step_name,
            prompt=prompt,
            primary_llm=self._get_llm(),
            parser=parser,
            inputs=inputs,
            config=config,
            fallback_llm=self._get_fallback_llm(),
        )

    def analyze_email(
        self,
        email: EmailInput,
        history: list[BaseMessage] | None = None,
    ) -> EmailAnalysis:
        """Step 1: Classify the email and extract structured metadata (`EmailAnalysis`)."""
        inputs = {**email.model_dump(), "history": history or []}
        return self._invoke(
            step_name="email_analysis",
            prompt=analysis_prompt,
            parser=analysis_parser,
            inputs=inputs,
        )

    def draft_reply(
        self,
        email: EmailInput,
        analysis: EmailAnalysis,
        history: list[BaseMessage] | None = None,
    ) -> ReplyDraft:
        """Step 2: Generate a guideline-compliant `ReplyDraft` using the email and its analysis."""
        return self._invoke(
            step_name="reply_drafting",
            prompt=reply_prompt,
            parser=reply_parser,
            inputs={
                "sender_name": email.sender_name,
                "subject": email.subject,
                "body": email.body,
                "category": analysis.category,
                "sentiment": analysis.sentiment,
                "urgency": analysis.urgency,
                "summary": analysis.summary,
                "key_details": ", ".join(analysis.key_details) or "None",
                "history": history or [],
            },
        )

    def process_email(self, email: EmailInput) -> EmailResponse:
        """Run the full pipeline: Guardrails -> PII Masking -> Memory -> Analysis -> Reply -> Guardrails -> HITL."""
        clean_email = validate_input_guardrails(email)
        masked_email = self.pii_masker.mask_email(clean_email)
        session_id = resolve_session_id(clean_email)
        history = self.session_memory.get_messages(session_id)

        analysis = self.analyze_email(masked_email, history=history)
        raw_reply = self.draft_reply(masked_email, analysis, history=history)
        safe_reply = validate_output_guardrails(raw_reply, analysis)
        masked_reply = ReplyDraft(
            subject=self.pii_masker.mask_text(safe_reply.subject),
            body=self.pii_masker.mask_text(safe_reply.body),
            needs_human_review=safe_reply.needs_human_review,
        )
        hitl_reply = self.hitl_middleware.apply(masked_reply)
        self.session_memory.add_customer_email(session_id, masked_email)
        return EmailResponse(analysis=analysis, reply=hitl_reply)

    def poll_and_process(self, limit: int = 5) -> list[dict[str, object]]:
        """Fetch unread IMAP emails and run the AI pipeline on each for HITL review."""
        unread = fetch_unread_emails(limit=limit)
        processed: list[dict[str, object]] = []
        for item in unread:
            result = self.process_email(item)
            processed.append({"email": item.model_dump(), "response": result.model_dump()})
        return processed

    def submit_review(self, decision: HumanReviewDecision) -> dict[str, object]:
        """Record a Human-in-the-Loop decision, update session memory, and send via SMTP if approved/edited."""
        if decision.decision in ("approved", "edited"):
            session_id = decision.session_id or (
                decision.recipient_email.strip().lower() if decision.recipient_email else None
            )
            final_subject = self.pii_masker.mask_text(
                decision.final_subject or "Re: Your Support Request"
            )
            final_body = self.pii_masker.mask_text(decision.final_body or "")
            self.session_memory.add_approved_reply(session_id, final_subject, final_body)

        if self.hitl_middleware.can_deliver(decision):
            send_email_smtp(
                to_email=decision.recipient_email or "",
                subject=decision.final_subject or "Re: Your Support Request",
                body=decision.final_body or "",
                in_reply_to=decision.in_reply_to,
            )
            return {"status": "sent", "review": decision.model_dump()}

        return {"status": "recorded", "review": decision.model_dump()}


def _invoke_with_retry(
    step_name: str,
    prompt: ChatPromptTemplate,
    llm: Any,
    parser: PydanticOutputParser[T],
    inputs: dict[str, Any],
) -> T:
    """Run `prompt | llm` through `RetryFallbackMiddleware` (backward-compatible helper)."""
    callbacks = get_callbacks()
    config = {"callbacks": callbacks} if callbacks else {}
    return RetryFallbackMiddleware(max_retries=LLM_MAX_RETRIES, backoff_seconds=0.0).execute(
        step_name=step_name,
        prompt=prompt,
        primary_llm=llm,
        parser=parser,
        inputs=inputs,
        config=config,
    )


def run_analysis_chain(email: EmailInput, llm: Any = None) -> EmailAnalysis:
    """Step 1: Classify the email and extract structured metadata (`EmailAnalysis`)."""
    return EmailService(llm=llm).analyze_email(email)


def run_reply_chain(
    email: EmailInput, analysis: EmailAnalysis, llm: Any = None
) -> ReplyDraft:
    """Step 2: Generate a guideline-compliant `ReplyDraft` using the email and its analysis."""
    return EmailService(llm=llm).draft_reply(email, analysis)


def process_email(email: EmailInput, llm: Any = None) -> EmailResponse:
    """Run the full pipeline: Input Guardrails -> Analysis -> Reply -> Output Guardrails -> HITL."""
    return EmailService(llm=llm).process_email(email)


def run_analysis_chain(email: EmailInput, llm: Any = None) -> EmailAnalysis:
    """Step 1: Classify the email and extract structured metadata (`EmailAnalysis`)."""
    return EmailService(llm=llm).analyze_email(email)


def run_reply_chain(
    email: EmailInput, analysis: EmailAnalysis, llm: Any = None
) -> ReplyDraft:
    """Step 2: Generate a guideline-compliant `ReplyDraft` using the email and its analysis."""
    return EmailService(llm=llm).draft_reply(email, analysis)


def process_email(email: EmailInput, llm: Any = None) -> EmailResponse:
    """Run the full pipeline: Input Guardrails -> Analysis -> Reply -> Output Guardrails."""
    return EmailService(llm=llm).process_email(email)

