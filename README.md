
Minimal LangChain + Pydantic + FastAPI project implementing the **AI Customer Email Assistant** architecture with **Human-in-the-Loop (HITL)** review instead of automated LLM-as-a-Judge evals.

## Project Structure (Minimal)

```text
langchain-course/
├── app/
│   ├── config.py          # Env config, hardcoded SAMPLE_EMAILS & REPLY_GUIDELINES
│   └── main.py            # FastAPI app entrypoint
├── api/
│   └── routes.py          # /health, /api/v1/emails/process, /api/v1/emails/review
├── models/
│   ├── llm.py             # ChatGroq LLM setup
│   └── schemas.py         # Pydantic schemas (EmailInput, EmailAnalysis, ReplyDraft, EmailResponse, HumanReviewDecision)
├── prompts/
│   └── templates.py       # ChatPromptTemplates with partial guidelines & validation error feedback
├── workflows/
│   ├── chains.py          # Analysis & Reply chains with Pydantic validation + 1x retry
│   └── hitl.py            # Human-in-the-Loop CLI review (approve / edit / reject)
├── utils/
│   └── guardrails.py      # Input & output guardrails
├── observability/
│   └── tracing.py         # Latency logging + optional LangSmith / Langfuse hooks
├── tests/
│   └── test_workflows.py  # Unit tests for guardrails, retry logic, and API
├── cli.py                 # Interactive CLI tool
├── .env.example
└── pyproject.toml
```

> **Omitted folders** (not needed for this problem statement): `agents/`, `tools/`, `memory/`, `knowledge_base/` (no embeddings/vector store), `evaluation/` (replaced by Human-in-the-Loop), `services/`, and Docker files.

## Setup

1. Ensure `.env` has your `GROQ_API_KEY` (see `.env.example`).
2. *(Optional)* For live Gmail (IMAP + SMTP), enable 2-Step Verification on your Google Account, create an **App Password**, and set `EMAIL_ADDRESS` and `EMAIL_APP_PASSWORD` in `.env`.
3. Install dependencies:
   ```bash
   uv sync
   ```

## Run CLI (with Human-in-the-Loop)

```bash
uv run python cli.py
```

Choose `m` in the CLI to watch your live Gmail inbox (polls unread emails via IMAP, runs HITL review, and sends approved/edited replies via SMTP).

## Run FastAPI Server

```bash
uv run uvicorn app.main:app --reload
```

- Health Check: `GET http://127.0.0.1:8000/health`
- Process Email: `POST http://127.0.0.1:8000/api/v1/emails/process`
- Human Review: `POST http://127.0.0.1:8000/api/v1/emails/review`
- Swagger Docs: `http://127.0.0.1:8000/docs`

## Run Tests

```bash
uv run pytest
```
