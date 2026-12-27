from models.schemas import EmailResponse, HumanReviewDecision


def human_review_cli(response: EmailResponse) -> HumanReviewDecision:
    """Run interactive Human-in-the-Loop review in the terminal.

    Displays whether review is recommended and lets the user approve, edit the subject/body,
    or reject the draft before any email is sent.
    """
    flag = "YES" if response.reply.needs_human_review else "NO"
    print(f"\nHuman review recommended: {flag}")
    while True:
        choice = input("Human-in-the-Loop [a]pprove / [e]dit / [r]eject: ").strip().lower()
        if choice in ("a", "approve"):
            return HumanReviewDecision(
                decision="approved",
                final_subject=response.reply.subject,
                final_body=response.reply.body,
            )
        if choice in ("e", "edit"):
            new_subject = input(f"Subject [{response.reply.subject}]: ").strip()
            new_body = input("New body (leave blank to keep draft): ").strip()
            notes = input("Reviewer notes (optional): ").strip() or None
            return HumanReviewDecision(
                decision="edited",
                final_subject=new_subject or response.reply.subject,
                final_body=new_body or response.reply.body,
                reviewer_notes=notes,
            )
        if choice in ("r", "reject"):
            notes = input("Reason for rejection: ").strip() or "Rejected by human reviewer."
            return HumanReviewDecision(decision="rejected", reviewer_notes=notes)
        print("Please enter 'a', 'e', or 'r'.")
