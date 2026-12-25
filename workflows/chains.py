import time
from typing import Any, TypeVar
from langchain_core.exceptions import OutputParserException
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, ValidationError
from models.llm import get_llm
from models.schemas import EmailAnalysis, EmailInput, EmailResponse, ReplyDraft
from observability.tracing import get_callbacks, log_step
from prompts.templates import (
    analysis_parser,
    analysis_prompt,
    reply_parser,
    reply_prompt,
)
from utils.guardrails import validate_input_guardrails, validate_output_guardrails

T = TypeVar("T", bound=BaseModel)


def _invoke_with_retry(
    step_name: str,
    prompt: ChatPromptTemplate,
    llm: Any,
    parser: PydanticOutputParser[T],
    inputs: dict[str, Any],
) -> T:
    """Invoke a LangChain prompt | llm chain and retry once on Pydantic validation failure."""
    chain = prompt | llm
    callbacks = get_callbacks()
    config = {"callbacks": callbacks} if callbacks else {}

    last_error: Exception | None = None
    for attempt in range(2):
        start = time.perf_counter()
        payload = {
            **inputs,
            "error_feedback": (
                ""
                if attempt == 0
                else f"\nYour previous output failed validation with error:\n{last_error}\n"
                "Return ONLY valid JSON matching the required schema."
            ),
        }
        response = chain.invoke(payload, config=config)
        raw_text = response.content if hasattr(response, "content") else str(response)
        try:
            parsed = parser.parse(raw_text)
            log_step(step_name, start, attempt=attempt + 1, status="ok")
            return parsed
        except (OutputParserException, ValidationError) as exc:
            last_error = exc
            log_step(step_name, start, attempt=attempt + 1, status="validation_error")

    raise ValueError(f"{step_name} failed validation after retry: {last_error}")


def run_analysis_chain(email: EmailInput, llm: Any = None) -> EmailAnalysis:
    """Step 1: Analyze and classify the customer email."""
    llm = llm or get_llm()
    return _invoke_with_retry(
        step_name="email_analysis",
        prompt=analysis_prompt,
        llm=llm,
        parser=analysis_parser,
        inputs=email.model_dump(),
    )


def run_reply_chain(
    email: EmailInput, analysis: EmailAnalysis, llm: Any = None
) -> ReplyDraft:
    """Step 2: Generate a guideline-compliant draft reply using the validated analysis."""
    llm = llm or get_llm()
    return _invoke_with_retry(
        step_name="reply_drafting",
        prompt=reply_prompt,
        llm=llm,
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
        },
    )


def process_email(email: EmailInput, llm: Any = None) -> EmailResponse:
    """Full pipeline: Input Guardrails -> Analysis -> Reply -> Output Guardrails."""
    clean_email = validate_input_guardrails(email)
    llm = llm or get_llm()
    analysis = run_analysis_chain(clean_email, llm=llm)
    raw_reply = run_reply_chain(clean_email, analysis, llm=llm)
    safe_reply = validate_output_guardrails(raw_reply, analysis)
    return EmailResponse(analysis=analysis, reply=safe_reply)
