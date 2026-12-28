import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
FALLBACK_GROQ_MODEL = os.getenv("FALLBACK_GROQ_MODEL", "llama-3.1-8b-instant")

# Middleware & Token Limiter settings
TOKEN_LIMIT = int(os.getenv("TOKEN_LIMIT", "500000"))
LLM_MAX_CALLS_PER_MINUTE = int(os.getenv("LLM_MAX_CALLS_PER_MINUTE", "30"))
LLM_RATE_LIMIT_WINDOW_SECONDS = float(os.getenv("LLM_RATE_LIMIT_WINDOW_SECONDS", "60"))
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "2"))
LLM_RETRY_BACKOFF_SECONDS = float(os.getenv("LLM_RETRY_BACKOFF_SECONDS", "0.5"))
MEMORY_COMPACT_AFTER_EMAILS = int(os.getenv("MEMORY_COMPACT_AFTER_EMAILS", "5"))
MEMORY_KEEP_RECENT_MESSAGES = int(os.getenv("MEMORY_KEEP_RECENT_MESSAGES", "4"))
API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

# Optional observability (LangSmith uses LANGCHAIN_TRACING_V2 / LANGSMITH_API_KEY automatically)
LANGFUSE_ENABLED = bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))

# Gmail / IMAP + SMTP settings for live email integration
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS", "")
EMAIL_APP_PASSWORD = os.getenv("EMAIL_APP_PASSWORD", "")
IMAP_HOST = os.getenv("IMAP_HOST", "imap.gmail.com")
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
EMAIL_POLL_INTERVAL = int(os.getenv("EMAIL_POLL_INTERVAL", "15"))

SAMPLE_EMAILS = [
    {
        "sender_name": "Anita",
        "subject": "Charged twice for my order",
        "body": "I was charged twice for order 4821. Please fix this today, I need the money back.",
    },
    {
        "sender_name": "Rahul",
        "subject": "Love the new dashboard",
        "body": "The new dashboard is great. Could you add dark mode?",
    },
    {
        "sender_name": "Meera",
        "subject": "App crashes on login",
        "body": "Every time I open the mobile app and enter my password, it crashes immediately.",
    },
]

REPLY_GUIDELINES = """
1. Be polite, concise, and professional.
2. Address the customer by name.
3. Never promise refunds or specific deadlines that are not confirmed in these guidelines.
4. Acknowledge frustration when sentiment is negative.
5. Ask a clarifying question when important details (such as order number, device, or account info) are missing.
6. Only state facts present in the customer email or these guidelines.
""".strip()
