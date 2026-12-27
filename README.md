# AI Customer Email Assistant

An end-to-end **AI Customer Email Assistant** built with **LangChain**, **Groq**, **Pydantic**, and **FastAPI**, featuring **Input/Output Guardrails**, **PII Masking**, **Multi-Turn Session Memory with Auto-Compaction**, **Middleware (Always-On HITL, LLM API Rate Limiter, Retries & Fallback LLM)**, a **50k Token Limiter**, **Centralized Exception Handling**, **LangSmith / Langfuse observability**, and **real-time Gmail integration (IMAP polling + SMTP reply delivery)**.

---

## Architecture

```mermaid
flowchart TD
    A["Email Source<br/>(Gmail IMAP / FastAPI / CLI)"] --> B["Input Guardrails<br/>(Non-empty, <=10k chars, Injection Check)"]
    B --> P["PII Masking<br/>(Email, Phone, Card, SSN, IP, Secrets)"]
    P --> M["Session Memory<br/>(InMemoryChatMessageHistory + Compaction > 5 Emails)"]
    M --> C["Step 1: Email Analysis Chain<br/>(MessagesPlaceholder + ChatGroq)"]
    C --> D{"Middleware Stack<br/>(50k Token Limiter, Rate Limiter, Retries & Fallback)"}
    D -- "Valid" --> E["Step 2: Reply Drafting Chain<br/>(MessagesPlaceholder + ChatGroq)"]
    E --> F{"Middleware Stack<br/>(50k Token Limiter, Rate Limiter, Retries & Fallback)"}
    F -- "Valid" --> G["Output Guardrails + PII Masking<br/>(Forbidden Promises & Sensitive Data Check)"]
    G --> H["Always-On HITL Middleware<br/>(No Threshold: Every Reply Requires Review)"]
    H -- "Approved / Edited" --> I["Save Approved Reply to Memory<br/>+ SMTP Delivery (STARTTLS / SSL)"]
    H -- "Rejected" --> J["Recorded & Not Sent<br/>(Excluded from AI Reply History)"]

    C -. "Traces" .-> K["Observability<br/>(LangSmith / Langfuse / Latency Logs)"]
    E -. "Traces" .-> K
    B -. "Errors" .-> X["Centralized Exception Handlers<br/>(AppError -> Structured JSON)"]
    D -. "Errors" .-> X
    F -. "Errors" .-> X
```

---

## Key Features

- **Service Layer (`services/email_service.py`)**:
  - `EmailService` orchestrates the end-to-end pipeline: Input Guardrails → PII Masking → Multi-Turn Memory → Analysis Chain → Reply Drafting Chain → Output Guardrails → Output PII Masking → Always-On HITL Middleware.
- **Middleware Layer (`middleware/`)**:
  - **Always-On Human-in-the-Loop (`middleware/human_in_the_loop.py`)**: `AlwaysHumanInTheLoopMiddleware` enforces `needs_human_review = True` on every reply with **no threshold**, and gates delivery via `can_deliver()` so only `approved` or `edited` decisions send.
  - **LLM API Hit Rate Limiter (`middleware/rate_limiter.py`)**: `LLMRateLimiter` enforces a thread-safe sliding-window call limit (`LLM_MAX_CALLS_PER_MINUTE`, default `30` calls per `60s`), raising `RateLimitExceededError` (`HTTP 429`) when exceeded.
  - **Retries Limit & Fallback LLM (`middleware/retry_fallback.py`)**: `RetryFallbackMiddleware` enforces token and rate limits before every call, retries up to `LLM_MAX_RETRIES` (default `2`) with `{error_feedback}` on validation failures or backoff (`LLM_RETRY_BACKOFF_SECONDS`) on API errors, and falls back to `FALLBACK_GROQ_MODEL` (`get_fallback_llm()`) if the primary LLM fails.
- **50k Token Limiter (`token_limiter/limiter.py`)**:
  - Thread-safe `TokenLimiter` defaulting to `DEFAULT_TOKEN_LIMIT = 50_000` (`TOKEN_LIMIT`).
  - Estimates input prompt tokens (including multi-turn `history`) before each LLM call and records actual `usage_metadata`/`token_usage` (or estimated usage) after each response, raising `TokenLimitExceededError` (`HTTP 429`) when the budget would be exceeded.
- **PII Masking (`pii_masking/masker.py`)**:
  - `PIIMasker` replaces sensitive data (`EMAIL`, `PHONE`, `CARD`, `SSN`, `IP`, `SECRET` API keys/Bearer tokens) with numbered placeholders (`[EMAIL_1]`, `[PHONE_1]`, etc.) before sending emails to the LLM and on drafted replies, while preserving `sender_email`, `message_id`, and short order IDs (e.g., `order 4821`).
- **Multi-Turn Email Context & Compaction (`memory/session_memory.py`)**:
  - Uses LangChain `InMemoryChatMessageHistory` per `session_id` (falling back to `sender_email` for live mail) and injects history via `MessagesPlaceholder(variable_name="history", optional=True)` in `prompts/templates.py`.
  - Records masked customer emails (`HumanMessage`) and human-approved/edited replies (`AIMessage`); rejected drafts are excluded.
  - **Auto-Compaction after 5 Emails**: Once a session exceeds `MEMORY_COMPACT_AFTER_EMAILS` (default `5`), older messages beyond `MEMORY_KEEP_RECENT_MESSAGES` (default `4`) are compacted into a single concise `SystemMessage` summary (`[Compacted summary of earlier emails:]`).
- **Centralized Exception Handling (`exceptions/`)**:
  - `exceptions/exceptions.py`: Defines `AppError` and domain subclasses (`GuardrailError` `422`, `LLMValidationError` `422`, `TokenLimitExceededError` `429`, `RateLimitExceededError` `429`, `LLMProviderError` `502`, `EmailDeliveryError` `502`).
  - `exceptions/handlers.py`: `register_exception_handlers(app)` maps exceptions to structured `{"error": {"code": ..., "message": ...}}` JSON responses.
- **Input & Output Guardrails (`utils/guardrails.py`)**:
  - **Input**: Enforces non-empty fields, 10,000-character body limit, and blocks prompt-injection patterns while preserving `sender_email`, `message_id`, and `session_id`.
  - **Output**: Flags forbidden refund promises and high-risk categories/sentiments.
- **Live Gmail IMAP + SMTP (`utils/email_client.py`)**:
  - Polls unread (`UNSEEN`) emails from `INBOX` via `imaplib.IMAP4_SSL`.
  - Sends approved/edited replies via `smtplib.SMTP` (`STARTTLS` on `587` or `SMTP_SSL` on `465`) with `In-Reply-To` and `References` threading headers.
- **Observability (`observability/tracing.py`)**:
  - Structured step latency logging (`step`, `latency_ms`, `attempt`, `status`), automatic **LangSmith** tracing, and optional **Langfuse** `CallbackHandler` support.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **LLM & Orchestration** | `langchain` (`ChatPromptTemplate`, `MessagesPlaceholder`, `PydanticOutputParser`, `InMemoryChatMessageHistory`), `langchain-groq` (`ChatGroq`) |
| **Validation & Schemas** | `pydantic` v2 |
| **API Server** | `fastapi`, `uvicorn` |
| **Email Transport** | Python stdlib `imaplib`, `smtplib`, `email` |
| **Observability** | LangSmith, Langfuse (optional), Python `logging` |
| **Testing** | `pytest`, FastAPI `TestClient` |
| **Package Management** | `uv` (`pyproject.toml`, `uv.lock`), Python `>=3.10` |

---

## Project Structure

```text
EmailAssistance_Bridgelabz/
├── app/
│   ├── config.py              # Env config, middleware/token/memory limits, IMAP/SMTP, guidelines
│   └── main.py                # FastAPI entrypoint with centralized exception handlers
├── api/
│   └── routes.py              # REST endpoints (/health, /usage, /emails/*, /sessions/*)
├── exceptions/
│   ├── __init__.py
│   ├── exceptions.py          # AppError hierarchy (Guardrail, TokenLimit, RateLimit, LLM, Delivery)
│   └── handlers.py            # Centralized FastAPI JSON exception handlers
├── memory/
│   ├── __init__.py
│   └── session_memory.py      # Per-session InMemoryChatMessageHistory + compaction (>5 emails)
├── middleware/
│   ├── __init__.py
│   ├── human_in_the_loop.py   # AlwaysHumanInTheLoopMiddleware (no threshold)
│   ├── rate_limiter.py        # Sliding-window LLM API hit limiter
│   └── retry_fallback.py      # Retry limit, backoff, and fallback LLM execution
├── models/
│   ├── llm.py                 # Primary & fallback ChatGroq factories
│   └── schemas.py             # Pydantic models (EmailInput, EmailAnalysis, ReplyDraft, etc.)
├── observability/
│   └── tracing.py             # Latency logging + LangSmith / Langfuse hooks
├── pii_masking/
│   ├── __init__.py
│   └── masker.py              # PIIMasker (email, phone, card, SSN, IP, secrets)
├── prompts/
│   └── templates.py           # ChatPromptTemplates with MessagesPlaceholder("history")
├── services/
│   ├── __init__.py
│   └── email_service.py       # EmailService orchestrating full pipeline & HITL review
├── token_limiter/
│   ├── __init__.py
│   └── limiter.py             # Thread-safe 50k TokenLimiter
├── utils/
│   ├── email_client.py        # Gmail IMAP unread fetcher & SMTP reply sender
│   └── guardrails.py          # Input & output safety guardrails
├── workflows/
│   ├── chains.py              # Backward-compatible chain exports
│   └── hitl.py                # Interactive CLI Human-in-the-Loop review
├── tests/
│   ├── test_exceptions.py
│   ├── test_middleware_and_token_limiter.py
│   ├── test_multi_turn_memory.py
│   ├── test_pii_masking.py
│   └── test_workflows.py
├── cli.py                     # Interactive CLI (sample, paste + session ID, live inbox watcher)
├── .env.example               # Environment variable template
├── .gitignore                 # Excludes .env, .venv/, __pycache__/, .pytest_cache/
└── pyproject.toml             # Project dependencies & pytest config
```

---

## Environment Variables

Copy `.env.example` to `.env` and fill in your values (`.env` is gitignored and never committed):

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `GROQ_API_KEY` | **Yes** | — | Groq API key for `ChatGroq` |
| `GROQ_MODEL` | No | `openai/gpt-oss-20b` | Primary Groq model identifier |
| `FALLBACK_GROQ_MODEL` | No | `llama-3.1-8b-instant` | Fallback Groq model when primary fails |
| `TOKEN_LIMIT` | No | `50000` | Maximum cumulative token budget |
| `LLM_MAX_CALLS_PER_MINUTE` | No | `30` | Max LLM API hits per rate-limit window |
| `LLM_RATE_LIMIT_WINDOW_SECONDS` | No | `60` | Rate-limiter sliding window in seconds |
| `LLM_MAX_RETRIES` | No | `2` | Max retry attempts before fallback LLM |
| `LLM_RETRY_BACKOFF_SECONDS` | No | `0.5` | Base backoff delay between API retries |
| `MEMORY_COMPACT_AFTER_EMAILS` | No | `5` | Compact older session history after N emails |
| `MEMORY_KEEP_RECENT_MESSAGES` | No | `4` | Recent messages kept verbatim on compaction |
| `LANGSMITH_TRACING` | No | `false` | Set `true` to enable LangSmith tracing |
| `LANGSMITH_ENDPOINT` | No | `https://api.smith.langchain.com` | LangSmith API endpoint |
| `LANGSMITH_API_KEY` | No | — | LangSmith API key |
| `LANGSMITH_PROJECT` | No | `langchain-course` | LangSmith project name |
| `EMAIL_ADDRESS` | Live Mail | — | Gmail address for IMAP/SMTP |
| `EMAIL_APP_PASSWORD` | Live Mail | — | 16-character Google App Password |
| `IMAP_HOST` | No | `imap.gmail.com` | IMAP server host |
| `IMAP_PORT` | No | `993` | IMAP SSL port |
| `SMTP_HOST` | No | `smtp.gmail.com` | SMTP server host |
| `SMTP_PORT` | No | `587` | SMTP port (`587` STARTTLS or `465` SSL) |
| `EMAIL_POLL_INTERVAL` | No | `15` | Inbox polling interval in seconds |
| `LANGFUSE_PUBLIC_KEY` | No | — | Optional Langfuse public key |
| `LANGFUSE_SECRET_KEY` | No | — | Optional Langfuse secret key |

---

## Setup & Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/ashishsrivastava1712/EmailAssistance_Bridgelabz.git
   cd EmailAssistance_Bridgelabz
   ```

2. **Install dependencies**
   ```bash
   uv sync
   ```

3. **Configure `.env`**
   ```bash
   cp .env.example .env
   ```
   - Add your `GROQ_API_KEY`.
   - *(Optional)* For **LangSmith**, set `LANGSMITH_TRACING=true` and your `LANGSMITH_API_KEY`.
   - *(Optional)* For **Live Gmail (IMAP + SMTP)**:
     1. Enable **2-Step Verification** on your Google Account.
     2. Go to **Google Account → Security → App passwords** and generate a 16-character App Password.
     3. Set `EMAIL_ADDRESS` and `EMAIL_APP_PASSWORD` in `.env`.

---

## Usage

### 1. Interactive CLI (Sample, Paste + Multi-Turn Session, or Live Gmail Watcher)

```bash
uv run python cli.py
```

- Enter `1`–`3` to test with built-in sample emails.
- Enter `p` to paste a custom email (with optional `Session ID` for multi-turn context).
- Enter `m` to watch your live Gmail inbox (polls unread emails every `EMAIL_POLL_INTERVAL` seconds, runs HITL review, and sends approved/edited replies via SMTP).

### 2. FastAPI Server

```bash
uv run uvicorn app.main:app --reload
```

Interactive Swagger docs: `http://127.0.0.1:8000/docs`

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Health check (`{"status": "healthy"}`) |
| `GET` | `/api/v1/usage` | Current 50k token budget and LLM API rate-limit status |
| `POST` | `/api/v1/emails/process` | Run guardrails, PII masking, multi-turn memory, analysis, and reply drafting |
| `POST` | `/api/v1/emails/poll` | Fetch unread emails via IMAP (`?limit=5`) and return drafted responses for HITL review |
| `POST` | `/api/v1/emails/review` | Record HITL decision (`approved`, `edited`, `rejected`), update session memory, and send via SMTP if `recipient_email` is provided |
| `GET` | `/api/v1/sessions/{session_id}/history` | Inspect stored multi-turn messages for a `session_id` |
| `DELETE` | `/api/v1/sessions/{session_id}` | Clear stored multi-turn history for a `session_id` |

---

## Running Tests

```bash
uv run pytest -v
```

The test suite (**21 tests**) covers:
- [test_workflows.py](tests/test_workflows.py): Input/output guardrails, validation retry logic, FastAPI endpoints, mocked IMAP/SMTP, and `EmailService`.
- [test_middleware_and_token_limiter.py](tests/test_middleware_and_token_limiter.py): Always-on HITL (no threshold), LLM API hit rate limiter, retry + fallback LLM, 50k token limiter, and `/api/v1/usage`.
- [test_pii_masking.py](tests/test_pii_masking.py): `PIIMasker` patterns (preserving order IDs) and end-to-end masking before LLM prompts and in replies.
- [test_exceptions.py](tests/test_exceptions.py): Centralized exception hierarchy and FastAPI JSON error handlers (`422`, `429`, `502`).
- [test_multi_turn_memory.py](tests/test_multi_turn_memory.py): `InMemoryChatMessageHistory` + `MessagesPlaceholder`, session isolation, rejected-reply exclusion, FastAPI session endpoints, and compaction after 5 emails.
