from models.schemas import HumanReviewDecision, ReplyDraft


class AlwaysHumanInTheLoopMiddleware:
    """Middleware that enforces Human-in-the-Loop review on every reply (no threshold).

    Regardless of urgency, sentiment, category, or model confidence, every drafted
    reply is marked `needs_human_review = True` and must be explicitly approved or
    edited by a human reviewer before delivery.
    """

    def apply(self, reply: ReplyDraft) -> ReplyDraft:
        """Force `needs_human_review=True` on the drafted reply."""
        if reply.needs_human_review:
            return reply
        return ReplyDraft(
            subject=reply.subject,
            body=reply.body,
            needs_human_review=True,
        )

    def can_deliver(self, decision: HumanReviewDecision) -> bool:
        """Return `True` only when a human explicitly approved or edited the draft."""
        return decision.decision in ("approved", "edited") and bool(decision.recipient_email)

