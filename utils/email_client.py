import email
from email.header import decode_header
from email.message import EmailMessage, Message
from email.utils import parseaddr
import imaplib
import re
import smtplib
from app import config
from models.schemas import EmailInput


def _require_email_credentials() -> tuple[str, str]:
    """Validate and return `(EMAIL_ADDRESS, EMAIL_APP_PASSWORD)` from config.

    Raises a `ValueError` if either value is missing or still set to a placeholder.
    """
    addr = config.EMAIL_ADDRESS.strip()
    pwd = config.EMAIL_APP_PASSWORD.strip()
    if not addr or addr == "your_email@gmail.com" or not pwd or pwd == "your_16_char_app_password":
        raise ValueError(
            "EMAIL_ADDRESS and EMAIL_APP_PASSWORD must be configured in .env "
            "(for Gmail, create an App Password in your Google Account security settings)."
        )
    return addr, pwd


def _decode_mime_header(raw_value: str | None) -> str:
    """Decode RFC 2047 encoded email headers (e.g. `=?UTF-8?...?=`) into plain text."""
    if not raw_value:
        return ""
    parts: list[str] = []
    for chunk, charset in decode_header(raw_value):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            parts.append(chunk)
    return "".join(parts).strip()


def _extract_body(msg: Message) -> str:
    """Extract the readable body from a MIME email message.

    Prefers `text/plain` parts (skipping attachments) and falls back to stripping HTML tags
    from `text/html` if no plain-text part is available.
    """
    if msg.is_multipart():
        html_fallback = ""
        for part in msg.walk():
            if part.get_content_disposition() == "attachment":
                continue
            content_type = part.get_content_type()
            payload = part.get_payload(decode=True)
            if not isinstance(payload, bytes):
                continue
            text = payload.decode(part.get_content_charset() or "utf-8", errors="replace").strip()
            if content_type == "text/plain" and text:
                return text
            if content_type == "text/html" and text and not html_fallback:
                html_fallback = re.sub(r"<[^>]+>", " ", text).strip()
        return html_fallback

    payload = msg.get_payload(decode=True)
    if isinstance(payload, bytes):
        return payload.decode(msg.get_content_charset() or "utf-8", errors="replace").strip()
    return str(msg.get_payload() or "").strip()


def fetch_unread_emails(limit: int = 10) -> list[EmailInput]:
    """Fetch the newest `limit` unread (`UNSEEN`) emails from the IMAP `INBOX`.

    Connects over SSL, retrieves full RFC822 messages (marking them as seen), and returns
    them as `EmailInput` objects ordered from newest to oldest.
    """
    addr, pwd = _require_email_credentials()
    results: list[EmailInput] = []

    with imaplib.IMAP4_SSL(config.IMAP_HOST, config.IMAP_PORT) as mail:
        mail.login(addr, pwd)
        mail.select("INBOX")
        status, data = mail.search(None, "UNSEEN")
        if status != "OK" or not data or not data[0]:
            return results

        msg_ids = data[0].split()[-limit:][::-1]
        for msg_id in msg_ids:
            fetch_status, msg_data = mail.fetch(msg_id, "(RFC822)")
            if fetch_status != "OK" or not msg_data:
                continue
            raw_bytes = next(
                (item[1] for item in msg_data if isinstance(item, tuple) and len(item) >= 2),
                None,
            )
            if not raw_bytes:
                continue

            parsed = email.message_from_bytes(raw_bytes)
            display_name, sender_addr = parseaddr(_decode_mime_header(parsed.get("From")))
            sender_name = display_name or sender_addr or "Customer"
            subject = _decode_mime_header(parsed.get("Subject")) or "(No Subject)"
            body = _extract_body(parsed) or "(Empty body)"
            message_id = (parsed.get("Message-ID") or "").strip() or None

            results.append(
                EmailInput(
                    sender_name=sender_name,
                    sender_email=sender_addr or None,
                    subject=subject,
                    body=body[:10_000],
                    message_id=message_id,
                )
            )

    return results


def send_email_smtp(
    to_email: str,
    subject: str,
    body: str,
    in_reply_to: str | None = None,
) -> None:
    """Send an email reply via SMTP (`STARTTLS` on port 587 or `SMTP_SSL` on port 465).

    When `in_reply_to` is provided, sets `In-Reply-To` and `References` headers so the
    reply stays in the original email thread.
    """
    addr, pwd = _require_email_credentials()
    msg = EmailMessage()
    msg["From"] = addr
    msg["To"] = to_email
    msg["Subject"] = subject
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = in_reply_to
    msg.set_content(body)

    if config.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT) as server:
            server.login(addr, pwd)
            server.send_message(msg)
    else:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT) as server:
            server.starttls()
            server.login(addr, pwd)
            server.send_message(msg)

