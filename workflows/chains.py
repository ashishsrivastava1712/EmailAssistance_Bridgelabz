"""Backward-compatible re-exports of email chain functions from the service layer."""

from services.email_service import (
    _invoke_with_retry,
    process_email,
    run_analysis_chain,
    run_reply_chain,
)

__all__ = [
    "_invoke_with_retry",
    "process_email",
    "run_analysis_chain",
    "run_reply_chain",
]
