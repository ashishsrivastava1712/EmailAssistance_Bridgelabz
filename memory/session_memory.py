from dataclasses import dataclass, field
import threading
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from app.config import MEMORY_COMPACT_AFTER_EMAILS, MEMORY_KEEP_RECENT_MESSAGES
from models.schemas import EmailInput

_COMPACT_PREFIX = "[Compacted summary of earlier emails:]"


def resolve_session_id(email: EmailInput) -> str | None:
    """Resolve a session ID from `email.session_id` or fallback to `email.sender_email`."""
    if email.session_id and email.session_id.strip():
        return email.session_id.strip()
    if email.sender_email and email.sender_email.strip():
        return email.sender_email.strip().lower()
    return None


@dataclass
class EmailSessionMemory:
    """Thread-safe store of per-session `InMemoryChatMessageHistory` instances with compaction."""

    compact_after_emails: int = MEMORY_COMPACT_AFTER_EMAILS
    keep_recent_messages: int = MEMORY_KEEP_RECENT_MESSAGES
    _sessions: dict[str, InMemoryChatMessageHistory] = field(
        default_factory=dict, init=False, repr=False
    )
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)

    def _compact_history(self, history: InMemoryChatMessageHistory) -> None:
        """Compact older messages into a short `SystemMessage` once email count exceeds threshold."""
        messages = list(history.messages)
        email_count = sum(isinstance(m, HumanMessage) for m in messages)
        already_compacted = any(isinstance(m, SystemMessage) for m in messages)
        should_compact = email_count > self.compact_after_emails or (
            already_compacted and len(messages) > self.keep_recent_messages + 1
        )
        if not should_compact or len(messages) <= self.keep_recent_messages:
            return

        older = messages[: -self.keep_recent_messages]
        recent = messages[-self.keep_recent_messages :]

        summary_lines: list[str] = []
        for msg in older:
            text = str(msg.content).strip()
            if isinstance(msg, SystemMessage) and text.startswith(_COMPACT_PREFIX):
                existing = text.removeprefix(_COMPACT_PREFIX).strip()
                if existing:
                    summary_lines.extend(existing.splitlines())
                continue
            first_line = text.splitlines()[0][:120]
            role = "Customer" if isinstance(msg, HumanMessage) else "Agent"
            summary_lines.append(f"- {role}: {first_line}")

        compacted_text = f"{_COMPACT_PREFIX}\n" + "\n".join(summary_lines[-10:])
        history.clear()
        history.add_message(SystemMessage(content=compacted_text))
        for msg in recent:
            history.add_message(msg)

    def get_history(self, session_id: str) -> InMemoryChatMessageHistory:
        """Return or create the `InMemoryChatMessageHistory` for `session_id`."""
        with self._lock:
            if session_id not in self._sessions:
                self._sessions[session_id] = InMemoryChatMessageHistory()
            return self._sessions[session_id]

    def get_messages(self, session_id: str | None) -> list[BaseMessage]:
        """Return a snapshot list of previous messages for `session_id` (empty if None)."""
        if not session_id:
            return []
        with self._lock:
            history = self._sessions.get(session_id)
            return list(history.messages) if history else []

    def add_customer_email(self, session_id: str | None, email: EmailInput) -> None:
        """Append a customer email as a `HumanMessage` to the session history."""
        if not session_id:
            return
        content = f"Customer ({email.sender_name}) - Subject: {email.subject}\n{email.body}"
        with self._lock:
            history = self._sessions.setdefault(session_id, InMemoryChatMessageHistory())
            history.add_message(HumanMessage(content=content))
            self._compact_history(history)

    def add_approved_reply(self, session_id: str | None, subject: str, body: str) -> None:
        """Append a human-approved/edited reply as an `AIMessage` to the session history."""
        if not session_id:
            return
        content = f"Approved Reply - Subject: {subject}\n{body}"
        with self._lock:
            history = self._sessions.setdefault(session_id, InMemoryChatMessageHistory())
            history.add_message(AIMessage(content=content))
            self._compact_history(history)

    def clear_session(self, session_id: str) -> None:
        """Clear all stored messages for `session_id`."""
        with self._lock:
            self._sessions.pop(session_id, None)

    def list_sessions(self) -> list[str]:
        """Return all active session IDs."""
        with self._lock:
            return list(self._sessions.keys())

