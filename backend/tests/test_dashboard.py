
from collections.abc import Generator
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import Interview, User
from app.routers.interview import MAX_AUDIO_SIZE


@pytest.fixture
def client(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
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
    from app.routers import interview as interview_router

    monkeypatch.setattr(
        interview_router,
        "check_rate_limit",
        lambda **kwargs: None,
    )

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


def test_start_interview_requires_authentication(client: TestClient):
    response = client.post(
        "/api/interview/start",
        json={
            "user_id": str(uuid4()),
            "role": "Software Developer",
        },
    )

    assert response.status_code == 401


def test_transcribe_audio_requires_authentication(client: TestClient):
    response = client.post(
        "/api/interview/transcribe",
        files={
            "audio": (
                "recording.webm",
                b"fake audio data",
                "audio/webm",
            )
        },
    )

    assert response.status_code == 401


def test_answer_rejects_another_users_interview(
    client: TestClient,
    db_session: Session,
):
    owner_id, _ = create_authenticated_user(db_session)
    attacker_id, attacker_token = create_authenticated_user(db_session)

    interview = Interview(
        user_id=owner_id,
        role="Software Developer",
        status="in_progress",
    )
    db_session.add(interview)
    db_session.commit()

    response = client.post(
        "/api/interview/answer",
        headers=auth_headers(attacker_token),
        json={
            "user_id": str(owner_id),
            "interview_id": str(interview.id),
            "answer": "This is an unauthorized answer.",
        },
    )

    assert attacker_id != owner_id
    assert response.status_code == 404
    assert response.json()["detail"] == "Interview not found."


def test_feedback_rejects_another_users_interview(
    client: TestClient,
    db_session: Session,
):
    owner_id, _ = create_authenticated_user(db_session)
    attacker_id, attacker_token = create_authenticated_user(db_session)

    interview = Interview(
        user_id=owner_id,
        role="Software Developer",
        status="awaiting_feedback",
    )
    db_session.add(interview)
    db_session.commit()

    response = client.post(
        "/api/interview/feedback",
        headers=auth_headers(attacker_token),
        json={
            "user_id": str(owner_id),
            "interview_id": str(interview.id),
        },
    )

    assert attacker_id != owner_id
    assert response.status_code == 404
    assert response.json()["detail"] == "Interview not found."


def test_transcribe_audio_returns_text(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    from app.routers import interview as interview_router

    _, token = create_authenticated_user(db_session)

    def mock_transcribe_audio_with_timestamps(
        audio_data: bytes,
        filename: str,
    ) -> dict:
        assert audio_data == b"fake audio data"
        assert filename == "recording.webm"

        return {
            "text": "Tell me about yourself.",
            "duration": 3.5,
            "words": [
                {
                    "word": "Tell",
                    "start": 0.0,
                    "end": 0.4,
                },
                {
                    "word": "yourself.",
                    "start": 1.0,
                    "end": 1.8,
                },
            ],
        }

    monkeypatch.setattr(
        interview_router,
        "transcribe_audio_with_timestamps",
        mock_transcribe_audio_with_timestamps,
    )

    response = client.post(
        "/api/interview/transcribe",
        headers=auth_headers(token),
        files={
            "audio": (
                "recording.webm",
                b"fake audio data",
                "audio/webm",
            )
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "text": "Tell me about yourself.",
        "duration": 3.5,
        "words": [
            {
                "word": "Tell",
                "start": 0.0,
                "end": 0.4,
            },
            {
                "word": "yourself.",
                "start": 1.0,
                "end": 1.8,
            },
        ],
    }


def test_transcribe_audio_rejects_non_audio_file(
    client: TestClient,
    db_session: Session,
):
    _, token = create_authenticated_user(db_session)

    response = client.post(
        "/api/interview/transcribe",
        headers=auth_headers(token),
        files={
            "audio": (
                "document.txt",
                b"some text",
                "text/plain",
            )
        },
    )

    assert response.status_code == 415


def test_transcribe_audio_rejects_empty_file(
    client: TestClient,
    db_session: Session,
):
    _, token = create_authenticated_user(db_session)

    response = client.post(
        "/api/interview/transcribe",
        headers=auth_headers(token),
        files={
            "audio": (
                "empty.webm",
                b"",
                "audio/webm",
            )
        },
    )

    assert response.status_code == 400


def test_transcribe_audio_rejects_files_over_10_mb(
    client: TestClient,
    db_session: Session,
):
    _, token = create_authenticated_user(db_session)

    response = client.post(
        "/api/interview/transcribe",
        headers=auth_headers(token),
        files={
            "audio": (
                "large.webm",
                b"a" * (MAX_AUDIO_SIZE + 1),
                "audio/webm",
            )
        },
    )

    assert response.status_code == 413


def test_transcribe_audio_handles_service_error(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    from app.routers import interview as interview_router
    from app.routers.interview import TranscriptionServiceError

    _, token = create_authenticated_user(db_session)

    def mock_transcribe_audio_with_timestamps(
        audio_data: bytes,
        filename: str,
    ) -> dict:
        raise TranscriptionServiceError("Transcription failed.")

    monkeypatch.setattr(
        interview_router,
        "transcribe_audio_with_timestamps",
        mock_transcribe_audio_with_timestamps,
    )

    response = client.post(
        "/api/interview/transcribe",
        headers=auth_headers(token),
        files={
            "audio": (
                "recording.webm",
                b"fake audio data",
                "audio/webm",
            )
        },
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Audio transcription is temporarily unavailable. Please try again."
    )
