import time
import httpx
from app.config import API_BASE_URL, EMAIL_POLL_INTERVAL, SAMPLE_EMAILS
from models.schemas import EmailInput, EmailResponse, HumanReviewDecision
from services.email_service import EmailService
from utils.email_client import fetch_unread_emails
from workflows.hitl import human_review_cli

email_service = EmailService()


def _process_email_via_backend(email: EmailInput) -> EmailResponse:
    """Send email to the running FastAPI server so Swagger/memory stay live, or fall back locally."""
    try:
        resp = httpx.post(
            f"{API_BASE_URL}/api/v1/emails/process",
            json=email.model_dump(),
            timeout=60.0,
        )
    except httpx.ConnectError:
        return email_service.process_email(email)

    if resp.status_code >= 400:
        detail = resp.json().get("error", {}).get("message") or resp.text
        raise RuntimeError(detail)
    return EmailResponse.model_validate(resp.json())


def _submit_review_via_backend(decision: HumanReviewDecision) -> dict[str, object]:
    """Send HITL decision to the running FastAPI server so session history updates live."""
    try:
        resp = httpx.post(
            f"{API_BASE_URL}/api/v1/emails/review",
            json=decision.model_dump(),
            timeout=30.0,
        )
    except httpx.ConnectError:
        return email_service.submit_review(decision)

    if resp.status_code >= 400:
        detail = resp.json().get("error", {}).get("message") or resp.text
        raise RuntimeError(detail)
    return dict(resp.json())


def _handle_single_email(email: EmailInput) -> None:
    """Process one email through the AI pipeline, run HITL review, and send via SMTP.

    Prints the analysis and draft reply, prompts the human reviewer to approve/edit/reject,
    and sends the final reply if approved/edited and `email.sender_email` is available.
    """
    try:
        result = _process_email_via_backend(email)
    except Exception as exc:
        print(f"\nError processing email: {exc}")
        return

    active_session_id = email.session_id or (
        email.sender_email.strip().lower() if email.sender_email else None
    )
    if active_session_id:
        print(f"\nSession ID : {active_session_id}")

    print("\nAnalysis:")
    print(f"  Category   : {result.analysis.category}")
    print(f"  Sentiment  : {result.analysis.sentiment}")
    print(f"  Urgency    : {result.analysis.urgency}")
    print(f"  Summary    : {result.analysis.summary}")
    print(f"  Key Details: {', '.join(result.analysis.key_details) or 'None'}")

    print("\nDraft Reply:")
    print(f"  Subject: {result.reply.subject}")
    print(f"  {result.reply.body}")

    decision = human_review_cli(result)
    print(f"\nHITL Result -> {decision.decision.upper()}")
    if decision.reviewer_notes:
        print(f"Notes: {decision.reviewer_notes}")

    if decision.decision in ("approved", "edited"):
        decision.session_id = email.session_id or (
            email.sender_email.strip().lower() if email.sender_email else None
        )
        decision.recipient_email = email.sender_email
        decision.in_reply_to = email.message_id
        decision.final_subject = decision.final_subject or result.reply.subject
        decision.final_body = decision.final_body or result.reply.body
        try:
            review_res = _submit_review_via_backend(decision)
            if review_res.get("status") == "sent":
                print(f"Reply sent via SMTP to {email.sender_email}.")
            else:
                print("Approved reply recorded in session memory.")
        except Exception as exc:
            print(f"Failed to send email via SMTP: {exc}")


def _watch_live_inbox() -> None:
    """Poll the Gmail IMAP inbox every `EMAIL_POLL_INTERVAL` seconds for unread emails.

    Each new email is processed through `_handle_single_email()`. Press Ctrl+C to stop
    watching and return to the main menu.
    """
    print(f"\nWatching inbox every {EMAIL_POLL_INTERVAL}s (press Ctrl+C to stop)...")
    try:
        while True:
            try:
                unread = fetch_unread_emails(limit=5)
            except Exception as exc:
                print(f"IMAP error: {exc}")
                return

            if not unread:
                print(".", end="", flush=True)
            else:
                print(f"\nFound {len(unread)} unread email(s).")
                for item in unread:
                    print(f"\n--- Incoming Email from {item.sender_name} <{item.sender_email}> ---")
                    print(f"Subject: {item.subject}")
                    _handle_single_email(item)

            time.sleep(EMAIL_POLL_INTERVAL)
    except KeyboardInterrupt:
        print("\nStopped watching inbox.")


def _get_email_from_user() -> EmailInput | str | None:
    """Display the CLI menu and return a sample email, pasted email, `'LIVE_MAIL'`, or `None`."""
    print("\nSample Emails:")
    for idx, item in enumerate(SAMPLE_EMAILS, start=1):
        print(f"  {idx}. [{item['sender_name']}] {item['subject']}")
    choice = input(
        f"\nSelect a sample email (1-{len(SAMPLE_EMAILS)}), 'p' to paste, 'm' to watch live mail, or 'exit': "
    ).strip().lower()

    if choice in ("exit", "quit", "q"):
        return None
    if choice in ("m", "mail", "live"):
        return "LIVE_MAIL"
    if choice.isdigit() and 1 <= int(choice) <= len(SAMPLE_EMAILS):
        sample = SAMPLE_EMAILS[int(choice) - 1]
        return EmailInput(**sample, session_id=f"sample-{choice}")
    if choice in ("p", "paste"):
        sender = input("Sender name: ").strip()
        subject = input("Subject: ").strip()
        body = input("Email body: ").strip()
        session_id = input("Session ID (optional, for multi-turn context): ").strip() or None
        return EmailInput(sender_name=sender, subject=subject, body=body, session_id=session_id)

    print("Invalid choice.")
    return _get_email_from_user()


def main() -> None:
    """Run the interactive CLI loop until the user chooses to exit."""
    print("=== AI Customer Email Assistant (CLI + Human-in-the-Loop) ===")
    while True:
        selection = _get_email_from_user()
        if selection is None:
            print("Goodbye!")
            break
        if selection == "LIVE_MAIL":
            _watch_live_inbox()
            continue
        _handle_single_email(selection)


if __name__ == "__main__":
    main()
