
import uuid
from datetime import UTC, datetime, timedelta

from groq import BadRequestError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import ChatConversation, ChatMessage, EducationProfile
from app.prompts.chat import build_chat_system_prompt
from app.services.groq_client import (
    call_with_rate_limit_retry,
    get_groq_client,
)

MAX_CONTEXT_MESSAGES = 20
MAX_MESSAGE_LENGTH = 4000


class ChatServiceError(Exception):
    """Raised when the career assistant cannot generate a response."""


def get_education_profile(
    db: Session,
    user_id,
) -> dict[str, str | None]:
    """Retrieve the authenticated user's education profile."""
    profile = db.scalar(
        select(EducationProfile).where(EducationProfile.user_id == user_id)
    )

    if not profile:
        return {}

    return {
        "education_level": profile.education_level,
        "qualification": profile.qualification,
        "stream": profile.stream,
        "specialization": profile.specialization,
        "study_year": profile.study_year,
        "career_goal": profile.career_goal,
    }


def create_chat_conversation(
    db: Session,
    user_id,
) -> ChatConversation:
    """Create and save a new conversation for the user."""
    conversation = ChatConversation(
        user_id=user_id,
        title="New chat",
    )

    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    return conversation


def get_chat_conversations(
    db: Session,
    user_id,
) -> list[ChatConversation]:
    """Return saved conversations, including the user's previous chat history."""
    try:
        # Preserve older messages by grouping unassigned messages into
        # one conversation instead of leaving them inaccessible.
        legacy_messages = list(
            db.scalars(
                select(ChatMessage)
                .where(
                    ChatMessage.user_id == user_id,
                    ChatMessage.conversation_id.is_(None),
                )
                .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
            ).all()
        )

        if legacy_messages:
            legacy_conversation = ChatConversation(
                user_id=user_id,
                title="Previous chat",
            )
            db.add(legacy_conversation)
            db.flush()

            for item in legacy_messages:
                item.conversation_id = legacy_conversation.id

            legacy_conversation.created_at = legacy_messages[0].created_at
            legacy_conversation.updated_at = legacy_messages[-1].created_at
            db.commit()

        statement = (
            select(ChatConversation)
            .where(ChatConversation.user_id == user_id)
            .order_by(
                ChatConversation.updated_at.desc(),
                ChatConversation.created_at.desc(),
            )
        )

        return list(db.scalars(statement).all())

    except Exception as exc:
        db.rollback()
        raise ChatServiceError(
            "Saved conversations could not be loaded."
        ) from exc


def get_recent_messages(
    db: Session,
    user_id,
    conversation_id: uuid.UUID,
) -> list[ChatMessage]:
    """Retrieve recent messages from one specific conversation only."""
    statement = (
        select(ChatMessage)
        .where(
            ChatMessage.user_id == user_id,
            ChatMessage.conversation_id == conversation_id,
        )
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(MAX_CONTEXT_MESSAGES)
    )

    messages = list(db.scalars(statement).all())
    messages.reverse()

    return messages


def send_chat_message(
    db: Session,
    user_id,
    conversation_id: uuid.UUID,
    message: str,
) -> dict[str, str]:
    """Generate a response and save both messages to one conversation."""
    cleaned_message = message.strip()

    if not cleaned_message:
        raise ValueError("Message cannot be empty.")

    if len(cleaned_message) > MAX_MESSAGE_LENGTH:
        raise ValueError(
            f"Message cannot exceed {MAX_MESSAGE_LENGTH} characters."
        )

    conversation_record = db.scalar(
        select(ChatConversation).where(
            ChatConversation.id == conversation_id,
            ChatConversation.user_id == user_id,
        )
    )

    if not conversation_record:
        raise ValueError("Conversation not found.")

    settings = get_settings()

    if not settings.GROQ_MODEL_FAST:
        raise ChatServiceError("GROQ_MODEL_FAST is not configured.")

    education_profile = get_education_profile(db, user_id)
    history = get_recent_messages(db, user_id, conversation_id)
    system_prompt = build_chat_system_prompt(education_profile)

    conversation = [{"role": "system", "content": system_prompt}]

    conversation.extend(
        {"role": item.role, "content": item.content}
        for item in history
        if item.role in {"user", "assistant"}
    )

    conversation.append(
        {"role": "user", "content": cleaned_message}
    )

    user_created_at = datetime.now(UTC)

    client = get_groq_client()

    try:
        completion = call_with_rate_limit_retry(
            lambda: client.chat.completions.create(
                model=settings.GROQ_MODEL_FAST,
                messages=conversation,
                temperature=0.5,
                max_completion_tokens=1500,
            )
        )

        if not completion.choices:
            raise ChatServiceError("The AI returned no response.")

        assistant_message = completion.choices[0].message.content

        if not assistant_message or not assistant_message.strip():
            raise ChatServiceError("The AI returned an empty response.")

        assistant_message = assistant_message.strip()

    except BadRequestError as exc:
        raise ChatServiceError(
            "The AI rejected the chat request. Please try again."
        ) from exc
    except ChatServiceError:
        raise
    except Exception as exc:
        raise ChatServiceError(
            "The AI career assistant is temporarily unavailable."
        ) from exc

    assistant_created_at = max(
        datetime.now(UTC),
        user_created_at + timedelta(microseconds=1),
    )

    try:
        # Use the first message as the conversation title.
        if conversation_record.title == "New chat":
            conversation_record.title = cleaned_message[:60]

        conversation_record.updated_at = assistant_created_at

        db.add_all(
            [
                ChatMessage(
                    user_id=user_id,
                    conversation_id=conversation_id,
                    role="user",
                    content=cleaned_message,
                    created_at=user_created_at,
                ),
                ChatMessage(
                    user_id=user_id,
                    conversation_id=conversation_id,
                    role="assistant",
                    content=assistant_message,
                    created_at=assistant_created_at,
                ),
            ]
        )

        db.commit()

    except Exception as exc:
        db.rollback()
        raise ChatServiceError(
            "The conversation could not be saved."
        ) from exc

    return {
        "user_message": cleaned_message,
        "assistant_message": assistant_message,
    }
