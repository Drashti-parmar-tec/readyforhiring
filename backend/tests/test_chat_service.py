
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.models import ChatMessage
from app.services import chat_service


@pytest.fixture
def user_id():
    return uuid4()


@pytest.fixture
def conversation_id():
    return uuid4()


@pytest.fixture
def mock_db():
    db = Mock()
    db.scalar.return_value = SimpleNamespace(title="New chat")
    return db


def mock_groq_client(response_text: str = "Here is some career advice."):
    completion = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=response_text)
            )
        ]
    )

    create = Mock(return_value=completion)

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=create)
        )
    )

    return client, create


def configure_chat_service(monkeypatch, client):
    monkeypatch.setattr(
        chat_service,
        "get_settings",
        lambda: SimpleNamespace(GROQ_MODEL_FAST="test-model"),
    )
    monkeypatch.setattr(
        chat_service,
        "get_groq_client",
        lambda: client,
    )
    monkeypatch.setattr(
        chat_service,
        "call_with_rate_limit_retry",
        lambda operation: operation(),
    )
    monkeypatch.setattr(
        chat_service,
        "get_education_profile",
        lambda db, uid: {"stream": "Engineering"},
    )
    monkeypatch.setattr(
        chat_service,
        "get_recent_messages",
        lambda db, uid, cid: [],
    )


def test_get_education_profile_returns_profile(mock_db, user_id):
    profile = SimpleNamespace(
        education_level="Undergraduate",
        qualification="B.Tech",
        stream="Engineering",
        specialization="Computer Science",
        study_year="Third year",
        career_goal="Software Developer",
    )

    mock_db.scalar.return_value = profile

    result = chat_service.get_education_profile(mock_db, user_id)

    assert result["education_level"] == "Undergraduate"
    assert result["qualification"] == "B.Tech"
    assert result["stream"] == "Engineering"
    assert result["specialization"] == "Computer Science"
    assert result["study_year"] == "Third year"
    assert result["career_goal"] == "Software Developer"


def test_get_education_profile_returns_empty_dict_when_missing(
    mock_db,
    user_id,
):
    mock_db.scalar.return_value = None

    result = chat_service.get_education_profile(mock_db, user_id)

    assert result == {}


def test_get_recent_messages_returns_chronological_history(
    mock_db,
    user_id,
    conversation_id,
):
    older_message = Mock(spec=ChatMessage)
    older_message.role = "user"
    older_message.content = "What career should I choose?"

    newer_message = Mock(spec=ChatMessage)
    newer_message.role = "assistant"
    newer_message.content = "Let's explore your interests."

    mock_db.scalars.return_value.all.return_value = [
        newer_message,
        older_message,
    ]

    result = chat_service.get_recent_messages(
        mock_db,
        user_id,
        conversation_id,
    )

    assert result == [older_message, newer_message]


def test_send_chat_message_saves_user_and_assistant_messages(
    monkeypatch,
    mock_db,
    user_id,
    conversation_id,
):
    client, create = mock_groq_client(
        "Build your Python skills first."
    )
    configure_chat_service(monkeypatch, client)

    result = chat_service.send_chat_message(
        mock_db,
        user_id,
        conversation_id,
        "  How can I become a developer?  ",
    )

    assert result["user_message"] == "How can I become a developer?"
    assert result["assistant_message"] == "Build your Python skills first."

    saved_messages = mock_db.add_all.call_args.args[0]

    assert len(saved_messages) == 2

    assert saved_messages[0].role == "user"
    assert saved_messages[0].content == "How can I become a developer?"
    assert saved_messages[0].conversation_id == conversation_id

    assert saved_messages[1].role == "assistant"
    assert saved_messages[1].content == "Build your Python skills first."
    assert saved_messages[1].conversation_id == conversation_id

    mock_db.commit.assert_called_once()
    create.assert_called_once()


def test_send_chat_message_rejects_empty_message(
    mock_db,
    user_id,
    conversation_id,
):
    with pytest.raises(ValueError, match="Message cannot be empty"):
        chat_service.send_chat_message(
            mock_db,
            user_id,
            conversation_id,
            "   ",
        )

    mock_db.commit.assert_not_called()


def test_send_chat_message_rejects_oversized_message(
    mock_db,
    user_id,
    conversation_id,
):
    oversized_message = "a" * (
        chat_service.MAX_MESSAGE_LENGTH + 1
    )

    with pytest.raises(ValueError, match="cannot exceed"):
        chat_service.send_chat_message(
            mock_db,
            user_id,
            conversation_id,
            oversized_message,
        )

    mock_db.commit.assert_not_called()


def test_send_chat_message_fails_when_conversation_does_not_exist(
    mock_db,
    user_id,
    conversation_id,
):
    mock_db.scalar.return_value = None

    with pytest.raises(ValueError, match="Conversation not found"):
        chat_service.send_chat_message(
            mock_db,
            user_id,
            conversation_id,
            "How do I prepare for interviews?",
        )


def test_send_chat_message_fails_when_model_is_not_configured(
    monkeypatch,
    mock_db,
    user_id,
    conversation_id,
):
    monkeypatch.setattr(
        chat_service,
        "get_settings",
        lambda: SimpleNamespace(GROQ_MODEL_FAST=""),
    )

    with pytest.raises(
        chat_service.ChatServiceError,
        match="not configured",
    ):
        chat_service.send_chat_message(
            mock_db,
            user_id,
            conversation_id,
            "How do I prepare for interviews?",
        )

    mock_db.commit.assert_not_called()


def test_send_chat_message_handles_ai_failure(
    monkeypatch,
    mock_db,
    user_id,
    conversation_id,
):
    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=Mock(
                    side_effect=RuntimeError("Provider unavailable")
                )
            )
        )
    )

    configure_chat_service(monkeypatch, client)

    with pytest.raises(
        chat_service.ChatServiceError,
        match="temporarily unavailable",
    ):
        chat_service.send_chat_message(
            mock_db,
            user_id,
            conversation_id,
            "How do I prepare for interviews?",
        )

    mock_db.commit.assert_not_called()


def test_send_chat_message_rolls_back_when_database_save_fails(
    monkeypatch,
    mock_db,
    user_id,
    conversation_id,
):
    client, _ = mock_groq_client()
    configure_chat_service(monkeypatch, client)

    mock_db.commit.side_effect = RuntimeError(
        "Database unavailable"
    )

    with pytest.raises(
        chat_service.ChatServiceError,
        match="could not be saved",
    ):
        chat_service.send_chat_message(
            mock_db,
            user_id,
            conversation_id,
            "How do I prepare for interviews?",
        )

    mock_db.rollback.assert_called_once()


def test_send_chat_message_saves_user_message_before_assistant_message(
    monkeypatch,
    mock_db,
    user_id,
    conversation_id,
):
    client, _ = mock_groq_client(
        "Here is some career advice."
    )
    configure_chat_service(monkeypatch, client)

    chat_service.send_chat_message(
        mock_db,
        user_id,
        conversation_id,
        "How can I improve my career prospects?",
    )

    saved_messages = mock_db.add_all.call_args.args[0]

    user_message = saved_messages[0]
    assistant_message = saved_messages[1]

    assert user_message.role == "user"
    assert assistant_message.role == "assistant"
    assert user_message.created_at < assistant_message.created_at
