from langchain_groq import ChatGroq
from app.config import FALLBACK_GROQ_MODEL, GROQ_API_KEY, GROQ_MODEL


def get_llm(temperature: float = 0.2) -> ChatGroq:
    """Create and return a configured `ChatGroq` LLM client.

    Uses `GROQ_MODEL` and `GROQ_API_KEY` from `app.config`, raising a `ValueError`
    if the API key is missing. Lower `temperature` keeps structured JSON outputs consistent.
    """
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is missing. Set it in your .env file.")
    return ChatGroq(model=GROQ_MODEL, api_key=GROQ_API_KEY, temperature=temperature)


def get_fallback_llm(temperature: float = 0.2) -> ChatGroq | None:
    """Create and return the configured fallback `ChatGroq` LLM client, if available."""
    if not GROQ_API_KEY or not FALLBACK_GROQ_MODEL:
        return None
    return ChatGroq(model=FALLBACK_GROQ_MODEL, api_key=GROQ_API_KEY, temperature=temperature)
