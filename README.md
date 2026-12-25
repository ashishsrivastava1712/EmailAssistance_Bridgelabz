# AI Customer Email Assistant

An end-to-end **AI Customer Email Assistant** built with **LangChain**, **Groq**, **Pydantic**, and **FastAPI**, featuring **Input/Output Guardrails**, **Pydantic structured-output validation with automatic retry**, **Human-in-the-Loop (HITL)** review, **LangSmith / Langfuse observability**, and **real-time Gmail integration (IMAP polling + SMTP reply delivery)**.

---

## Architecture

```mermaid
flowchart TD
    A["Email Source<br/>(Gmail IMAP / FastAPI / CLI)"] --> B["Input Guardrails<br/>(Non-empty, <=10k chars, Injection Check)"]
    B --> C["Step 1: Email Analysis Chain<br/>(ChatPromptTemplate | ChatGroq)"]
    C --> D{"Pydantic Parser<br/>(EmailAnalysis)"}
    D -- "Validation Error (1x)" --> C
    D -- "Valid" --> E["Step 2: Reply Drafting Chain<br/>(ChatPromptTemplate | ChatGroq)"]
    E --> F{"Pydantic Parser<br/>(ReplyDraft)"}
    F -- "Validation Error (1x)" --> E
    F -- "Valid" --> G["Output Guardrails<br/>(Forbidden Promises & HITL Escalation)"]
    G --> H["Human-in-the-Loop Review<br/>(Approve / Edit / Reject)"]
    H -- "Approved / Edited" --> I["SMTP Delivery<br/>(Gmail STARTTLS + In-Reply-To Threading)"]
    H -- "Rejected" --> J["Logged & Discarded"]

    C -. "Traces" .-> K["Observability<br/>(LangSmith / Langfuse / Latency Logs)"]
    E -. "Traces" .-> K
```

---

## Key Features

- **Two-Stage LangChain Pipeline (`workflows/chains.py`)**:
  1. **Email Analysis**: Classifies `category` (`billing`, `technical`, `refund`, `feature_request`, `general`), `sentiment` (`positive`, `neutral`, `negative`), `urgency` (`low`, `medium`, `high`), `summary`, and `key_details`.
  2. **Reply Drafting**: Generates a customer-ready subject, body, and `needs_human_review` flag conditioned on company `REPLY_GUIDELINES` and the validated analysis.
- **Automatic Validation & Retry**: Uses `PydanticOutputParser` (`EmailAnalysis`, `ReplyDraft`) and retries once with the exact validation error fed back into `{error_feedback}` if parsing fails.
- **Input & Output Guardrails (`utils/guardrails.py`)**:
  - **Input**: Enforces non-empty fields, 10,000-character body limit, and blocks prompt-injection patterns (e.g., `"ignore previous instructions"`, `"reveal system prompt"`, `"bypass guidelines"`).
  - **Output**: Flags `needs_human_review = True` if the draft contains forbidden promises (e.g., `"guaranteed refund"`, `"100% refund"`, `"refund within 24 hours"`, `"money back today"`), or when `urgency == "high"`, `category in ("billing", "refund")`, or `sentiment == "negative"`.
- **Human-in-the-Loop (HITL) Review (`workflows/hitl.py`)**: Every reply goes through human approval (`approve`, `edit`, or `reject`) before being sent.
- **Live Gmail IMAP + SMTP (`utils/email_client.py`)**:
  - Polls unread (`UNSEEN`) emails from `INBOX` (newest first) via `imaplib.IMAP4_SSL`.
  - Sends approved/edited replies via `smtplib.SMTP` (`STARTTLS` on port `587` or `SMTP_SSL` on port `465`) with `In-Reply-To` and `References` headers for proper email threading.
- **Observability (`observability/tracing.py`)**:
  - Structured step latency logging (`step`, `latency_ms`, `attempt`, `status`).
  - Automatic **LangSmith** tracing via environment variables.
  - Optional **Langfuse** `CallbackHandler` support.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **LLM & Orchestration** | `langchain` (`ChatPromptTemplate`, `PydanticOutputParser`), `langchain-groq` (`ChatGroq`, default `openai/gpt-oss-20b`) |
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
│   ├── config.py              # Env config, IMAP/SMTP settings, sample emails & reply guidelines
│   └── main.py                # FastAPI application entrypoint
├── api/
│   └── routes.py              # REST endpoints (/health, /process, /poll, /review)
├── models/
│   ├── llm.py                 # ChatGroq LLM factory
│   └── schemas.py             # Pydantic models (EmailInput, EmailAnalysis, ReplyDraft, EmailResponse, HumanReviewDecision)
├── prompts/
│   └── templates.py           # ChatPromptTemplates with partial guidelines & format instructions
├── workflows/
│   ├── chains.py              # Analysis & Reply chains with Pydantic validation + 1x retry
│   └── hitl.py                # Interactive CLI Human-in-the-Loop review
├── utils/
│   ├── email_client.py        # Gmail IMAP unread fetcher & SMTP reply sender
│   └── guardrails.py          # Input & output safety guardrails
├── observability/
│   └── tracing.py             # Latency logging + LangSmith / Langfuse hooks
├── tests/
│   └── test_workflows.py      # Unit tests (guardrails, retry logic, FastAPI, mocked IMAP/SMTP)
├── cli.py                     # Interactive CLI (sample emails, paste, or live inbox watcher)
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
| `GROQ_MODEL` | No | `openai/gpt-oss-20b` | Groq model identifier |
| `LANGSMITH_TRACING` | No | `false` | Set `true` to enable LangSmith tracing |
| `LANGSMITH_ENDPOINT` | No | `https://api.smith.langchain.com` | LangSmith API endpoint (use `https://eu.api.smith.langchain.com` for EU) |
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

### 1. Interactive CLI (Sample, Paste, or Live Gmail Watcher)

```bash
uv run python cli.py
```

- Enter `1`–`3` to test with built-in sample emails.
- Enter `p` to paste a custom email.
- Enter `m` to watch your live Gmail inbox (polls unread emails every `EMAIL_POLL_INTERVAL` seconds, runs HITL review, and sends approved/edited replies via SMTP).

### 2. FastAPI Server

```bash
uv run uvicorn app.main:app --reload
```

Interactive Swagger docs: `http://127.0.0.1:8000/docs`

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Health check (`{"status": "healthy"}`) |
| `POST` | `/api/v1/emails/process` | Run guardrails + analysis + reply drafting on an `EmailInput` payload |
| `POST` | `/api/v1/emails/poll` | Fetch unread emails via IMAP (`?limit=5`) and return drafted responses for HITL review |
| `POST` | `/api/v1/emails/review` | Record HITL decision (`approved`, `edited`, `rejected`); sends via SMTP if `recipient_email` is provided |

---

## Running Tests

```bash
uv run pytest -v
```

The test suite (`tests/test_workflows.py`) covers:
- Input guardrail validation (empty fields & prompt injection blocking)
- Output guardrail HITL escalation
- Pydantic validation retry logic (1x retry on malformed LLM JSON)
- FastAPI `/health` and `/api/v1/emails/review` endpoints
- IMAP unread email parsing and SMTP reply delivery (mocked)
