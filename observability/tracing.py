import logging
import time
from typing import Any
from app.config import LANGFUSE_ENABLED

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("email_assistant")


def get_callbacks() -> list[Any]:
    """Return optional Langfuse callback handlers if Langfuse keys are configured.

    LangSmith tracing is picked up automatically by LangChain via environment variables.
    """
    if not LANGFUSE_ENABLED:
        return []
    try:
        from langfuse.langchain import CallbackHandler
        return [CallbackHandler()]
    except Exception as exc:
        logger.warning("Langfuse configured but handler unavailable: %s", exc)
        return []


def log_step(step: str, start_time: float, **meta: Any) -> None:
    """Compute elapsed milliseconds since `start_time` and log step telemetry."""
    latency_ms = round((time.perf_counter() - start_time) * 1000, 1)
    logger.info("step=%s latency_ms=%s meta=%s", step, latency_ms, meta)
