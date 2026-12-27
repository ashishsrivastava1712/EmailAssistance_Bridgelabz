import json
from types import SimpleNamespace
from langchain_core.runnables import RunnableLambda

from models.schemas import EmailInput
from pii_masking import PIIMasker
from services.email_service import EmailService


def test_pii_masker_masks_sensitive_fields_and_preserves_order_id() -> None:
    masker = PIIMasker()
    text = (
        "Contact me at anita.sharma@example.com or +1-555-234-5678. "
        "My card 4532-1234-5678-9012, SSN 123-45-6789, IP 192.168.1.42, "
        "and key gsk_abcdefghijklmnop1234 were used on order 4821."
    )
    masked, mapping = masker.mask_with_mapping(text)

    assert "anita.sharma@example.com" not in masked
    assert "555-234-5678" not in masked
    assert "4532-1234-5678-9012" not in masked
    assert "123-45-6789" not in masked
    assert "192.168.1.42" not in masked
    assert "gsk_abcdefghijklmnop1234" not in masked
    assert "order 4821" in masked
    assert "[EMAIL_1]" in masked
    assert "[PHONE_1]" in masked
    assert "[CARD_1]" in masked
    assert "[SSN_1]" in masked
    assert "[IP_1]" in masked
    assert "[SECRET_1]" in masked
    assert mapping["[EMAIL_1]"] == "anita.sharma@example.com"


def test_email_service_masks_pii_before_llm_and_in_reply() -> None:
    seen_prompts: list[str] = []
    responses = iter(
        [
            json.dumps(
                {
                    "category": "billing",
                    "sentiment": "negative",
                    "urgency": "high",
                    "summary": "Billing issue.",
                    "key_details": [],
                }
            ),
            json.dumps(
                {
                    "subject": "Re: Card issue",
                    "body": "Hi Anita, we masked your email anita@example.com.",
                    "needs_human_review": False,
                }
            ),
        ]
    )

    def capturing_llm(prompt_val: object) -> SimpleNamespace:
        seen_prompts.append(str(prompt_val))
        return SimpleNamespace(content=next(responses))

    service = EmailService(llm=RunnableLambda(capturing_llm))
    email = EmailInput(
        sender_name="Anita",
        sender_email="anita@example.com",
        subject="Card 4532 1234 5678 9012 charged",
        body="Call me at 555-867-5309 or email anita@example.com.",
        message_id="<msg-1@example.com>",
    )

    result = service.process_email(email)

    # Raw PII never reaches the LLM prompts
    combined_prompts = "\n".join(seen_prompts)
    assert "anita@example.com" not in combined_prompts
    assert "555-867-5309" not in combined_prompts
    assert "4532 1234 5678 9012" not in combined_prompts

    # Raw PII is also masked in the drafted reply, and HITL is always True
    assert "anita@example.com" not in result.reply.body
    assert "[EMAIL_1]" in result.reply.body
    assert result.reply.needs_human_review is True

