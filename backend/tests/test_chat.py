
from collections.abc import Generator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import ChatConversation, ChatMessage, User


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    testing_session_local = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    Base.metadata.create_all(bind=test_engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture
def db_session(client: TestClient) -> Generator[Session, None, None]:
    override = app.dependency_overrides[get_db]
    db_generator = override()
    db = next(db_generator)

    try:
        yield db
    finally:
        db.close()
        db_generator.close()


def create_authenticated_user(
    db_session: Session,
    user_id: UUID | None = None,
) -> tuple[UUID, str]:
    user_id = user_id or uuid4()

    user = User(
        id=user_id,
        full_name="Test User",
        email=f"{user_id}@example.com",
        password_hash="test-password-hash",
        language="en",
    )

    db_session.add(user)
    db_session.commit()

    from app.security import create_access_token

    return user_id, create_access_token(user_id)


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_conversation(
    db_session: Session,
    user_id: UUID,
    title: str = "New chat",
) -> ChatConversation:
    conversation = ChatConversation(
        user_id=user_id,
        title=title,
    )
    db_session.add(conversation)
    db_session.commit()
    db_session.refresh(conversation)
    return conversation


def test_list_conversations_requires_authentication(client: TestClient):
    response = client.get("/api/chat/conversations")

    assert response.status_code == 401


def test_create_conversation_requires_authentication(client: TestClient):
    response = client.post("/api/chat/conversations")

    assert response.status_code == 401


def test_create_conversation_returns_saved_conversation(
    client: TestClient,
    db_session: Session,
):
    user_id, token = create_authenticated_user(db_session)

    response = client.post(
        "/api/chat/conversations",
        headers=auth_headers(token),
    )

    assert response.status_code == 201

    data = response.json()

    assert data["id"]
    assert data["title"] == "New chat"

    conversation = db_session.get(
        ChatConversation,
        UUID(data["id"]),
    )

    assert conversation is not None
    assert conversation.user_id == user_id


def test_list_conversations_returns_only_current_users_conversations(
    client: TestClient,
    db_session: Session,
):
    owner_id, owner_token = create_authenticated_user(db_session)
    other_user_id, _ = create_authenticated_user(db_session)

    owner_conversation = create_conversation(
        db_session,
        owner_id,
        "My conversation",
    )
    create_conversation(
        db_session,
        other_user_id,
        "Another user's conversation",
    )

    response = client.get(
        "/api/chat/conversations",
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 200

    conversations = response.json()["conversations"]

    assert len(conversations) == 1
    assert conversations[0]["id"] == str(owner_conversation.id)
    assert conversations[0]["title"] == "My conversation"


def test_get_conversation_history_requires_authentication(
    client: TestClient,
):
    response = client.get(
        f"/api/chat/conversations/{uuid4()}/history"
    )

    assert response.status_code == 401


def test_send_chat_message_requires_authentication(
    client: TestClient,
):
    response = client.post(
        f"/api/chat/conversations/{uuid4()}/message",
        json={"message": "How can I become a software developer?"},
    )

    assert response.status_code == 401


def test_send_chat_message_returns_ai_response(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    user_id, token = create_authenticated_user(db_session)
    conversation = create_conversation(db_session, user_id)

    def mock_send_chat_message(
        db,
        user_id,
        conversation_id,
        message,
    ):
        assert db is not None
        assert user_id == user_id_expected
        assert conversation_id == conversation.id
        assert message == "How can I become a software developer?"

        return {
            "user_message": message,
            "assistant_message": (
                "Start by learning Python and building projects."
            ),
        }

    user_id_expected = user_id

    monkeypatch.setattr(
        "app.routers.chat.send_chat_message",
        mock_send_chat_message,
    )

    response = client.post(
        f"/api/chat/conversations/{conversation.id}/message",
        headers=auth_headers(token),
        json={"message": "How can I become a software developer?"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "user_message": "How can I become a software developer?",
        "assistant_message": (
            "Start by learning Python and building projects."
        ),
    }


def test_send_chat_message_handles_service_error(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    user_id, token = create_authenticated_user(db_session)
    conversation = create_conversation(db_session, user_id)

    from app.routers.chat import ChatServiceError

    def mock_send_chat_message(
        db,
        user_id,
        conversation_id,
        message,
    ):
        raise ChatServiceError(
            "The AI career assistant is temporarily unavailable."
        )

    monkeypatch.setattr(
        "app.routers.chat.send_chat_message",
        mock_send_chat_message,
    )

    response = client.post(
        f"/api/chat/conversations/{conversation.id}/message",
        headers=auth_headers(token),
        json={"message": "Help me prepare for interviews."},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "The AI career assistant is temporarily unavailable."
    )


def test_send_chat_message_rejects_empty_message(
    client: TestClient,
    db_session: Session,
):
    user_id, token = create_authenticated_user(db_session)
    conversation = create_conversation(db_session, user_id)

    response = client.post(
        f"/api/chat/conversations/{conversation.id}/message",
        headers=auth_headers(token),
        json={"message": ""},
    )

    assert response.status_code == 422


def test_send_chat_message_rejects_oversized_message(
    client: TestClient,
    db_session: Session,
):
    user_id, token = create_authenticated_user(db_session)
    conversation = create_conversation(db_session, user_id)

    response = client.post(
        f"/api/chat/conversations/{conversation.id}/message",
        headers=auth_headers(token),
        json={"message": "a" * 4001},
    )

    assert response.status_code == 422


def test_send_chat_message_rejects_another_users_conversation(
    client: TestClient,
    db_session: Session,
):
    _, token = create_authenticated_user(db_session)
    other_user_id, _ = create_authenticated_user(db_session)

    other_conversation = create_conversation(
        db_session,
        other_user_id,
    )

    response = client.post(
        f"/api/chat/conversations/{other_conversation.id}/message",
        headers=auth_headers(token),
        json={"message": "Hello"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Conversation not found."


def test_chat_history_returns_only_current_conversation_messages(
    client: TestClient,
    db_session: Session,
):
    owner_id, owner_token = create_authenticated_user(db_session)
    other_user_id, _ = create_authenticated_user(db_session)

    conversation = create_conversation(
        db_session,
        owner_id,
        "Resume help",
    )
    other_conversation = create_conversation(
        db_session,
        other_user_id,
        "Private conversation",
    )

    older_time = datetime(2025, 1, 1, tzinfo=UTC)
    newer_time = datetime(2025, 1, 1, 0, 0, 1, tzinfo=UTC)

    db_session.add_all(
        [
            ChatMessage(
                user_id=owner_id,
                conversation_id=conversation.id,
                role="user",
                content="How do I improve my resume?",
                created_at=older_time,
            ),
            ChatMessage(
                user_id=owner_id,
                conversation_id=conversation.id,
                role="assistant",
                content="Focus on measurable achievements.",
                created_at=newer_time,
            ),
            ChatMessage(
                user_id=other_user_id,
                conversation_id=other_conversation.id,
                role="user",
                content="This message is private.",
                created_at=older_time,
            ),
        ]
    )
    db_session.commit()

    response = client.get(
        f"/api/chat/conversations/{conversation.id}/history",
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 200

    messages = response.json()["messages"]

    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "How do I improve my resume?"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["content"] == (
        "Focus on measurable achievements."
    )

    assert all(
        "private" not in message["content"]
        for message in messages
    )


def test_chat_history_returns_empty_list_for_another_users_conversation(
    client: TestClient,
    db_session: Session,
):
    _, token = create_authenticated_user(db_session)
    other_user_id, _ = create_authenticated_user(db_session)

    other_conversation = create_conversation(
        db_session,
        other_user_id,
    )

    db_session.add(
        ChatMessage(
            user_id=other_user_id,
            conversation_id=other_conversation.id,
            role="user",
            content="This message must stay private.",
        )
    )
    db_session.commit()

    response = client.get(
        f"/api/chat/conversations/{other_conversation.id}/history",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json() == {"messages": []}


def test_chat_history_returns_empty_list_for_new_conversation(
    client: TestClient,
    db_session: Session,
):
    user_id, token = create_authenticated_user(db_session)
    conversation = create_conversation(db_session, user_id)

    response = client.get(
        f"/api/chat/conversations/{conversation.id}/history",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json() == {"messages": []}
