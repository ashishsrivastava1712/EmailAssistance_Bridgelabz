from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from app.config import REPLY_GUIDELINES
from models.schemas import EmailAnalysis, ReplyDraft

analysis_parser = PydanticOutputParser(pydantic_object=EmailAnalysis)
reply_parser = PydanticOutputParser(pydantic_object=ReplyDraft)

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
        (
            "human",
            "Sender: {sender_name}\n"
            "Subject: {subject}\n"
            "Body: {body}\n"
            "{error_feedback}",
        ),
    ]
).partial(format_instructions=analysis_parser.get_format_instructions())

reply_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a customer support assistant drafting a reply.\n"
            "Follow these company guidelines strictly:\n{guidelines}\n\n"
            "{format_instructions}",
        ),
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
