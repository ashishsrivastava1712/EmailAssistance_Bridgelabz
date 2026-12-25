import time
from app.config import EMAIL_POLL_INTERVAL, SAMPLE_EMAILS
from models.schemas import EmailInput
from utils.email_client import fetch_unread_emails, send_email_smtp
from workflows.chains import process_email
from workflows.hitl import human_review_cli


def _handle_single_email(email: EmailInput) -> None:
    """Process one email, run HITL review, and send via SMTP if approved."""
    try:
        result = process_email(email)
    except Exception as exc:
        print(f"\nError processing email: {exc}")
        return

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

    if decision.decision in ("approved", "edited") and email.sender_email:
        try:
            send_email_smtp(
                to_email=email.sender_email,
                subject=decision.final_subject or result.reply.subject,
                body=decision.final_body or result.reply.body,
                in_reply_to=email.message_id,
            )
            print(f"Reply sent via SMTP to {email.sender_email}.")
        except Exception as exc:
            print(f"Failed to send email via SMTP: {exc}")


def _watch_live_inbox() -> None:
    """Poll IMAP inbox for unread emails and process each with HITL + SMTP."""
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
        return EmailInput(**SAMPLE_EMAILS[int(choice) - 1])
    if choice in ("p", "paste"):
        sender = input("Sender name: ").strip()
        subject = input("Subject: ").strip()
        body = input("Email body: ").strip()
        return EmailInput(sender_name=sender, subject=subject, body=body)

    print("Invalid choice.")
    return _get_email_from_user()


def main() -> None:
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
