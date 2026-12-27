from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from app.config import REPLY_GUIDELINES
from models.schemas import EmailAnalysis, ReplyDraft

# Structured output parsers for the two LLM steps
analysis_parser = PydanticOutputParser(pydantic_object=EmailAnalysis)
reply_parser = PydanticOutputParser(pydantic_object=ReplyDraft)

# Step 1 prompt: classify the email and extract key details as JSON
analysis_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a customer support email analyzer. Extract structured metadata from the email.\n"
            "Allowed category values: billing, technical, refund, feature_request, general.\n"
            "Allowed sentiment values: positive, neutral, negative.\n"
            "Allowed urgency values: low, medium, high.\n"
            "{format_instructions}",
        ),
        MessagesPlaceholder(variable_name="history", optional=True),
        (
            "human",
            "Sender: {sender_name}\n"
            "Subject: {subject}\n"
            "Body: {body}\n"
            "{error_feedback}",
        ),
    ]
).partial(format_instructions=analysis_parser.get_format_instructions())

# Step 2 prompt: draft a polite reply following company guidelines
reply_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a customer support assistant drafting a reply.\n"
            "Follow these company guidelines strictly:\n{guidelines}\n\n"
            "{format_instructions}",
        ),
        MessagesPlaceholder(variable_name="history", optional=True),
        (
            "human",
            "Customer Name: {sender_name}\n"
            "Original Subject: {subject}\n"
            "Original Body: {body}\n\n"
            "Email Analysis:\n"
            "- Category: {category}\n"
            "- Sentiment: {sentiment}\n"
            "- Urgency: {urgency}\n"
            "- Summary: {summary}\n"
            "- Key Details: {key_details}\n"
            "{error_feedback}",
        ),
    ]
).partial(
    guidelines=REPLY_GUIDELINES,
    format_instructions=reply_parser.get_format_instructions(),
)
