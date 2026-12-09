
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_current_user
from app.main import app
from app.routers.interview import MAX_AUDIO_SIZE

client = TestClient(app)


@pytest.fixture
def authenticated_client(monkeypatch):
    """Simulate an authenticated user without using the real rate-limit DB."""
    from app.routers import interview as interview_router

    # Router tests should not write to the configured Neon database.
    # The dedicated rate-limiter tests cover the real database behavior.
    monkeypatch.setattr(
        interview_router,
        "check_rate_limit",
        lambda **kwargs: None,
        raising=False,
    )

    previous_override = app.dependency_overrides.get(get_current_user)

    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=uuid4(),
    )

    try:
        yield client
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override


def test_transcribe_audio_requires_authentication():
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


def test_transcribe_audio_returns_text(authenticated_client, monkeypatch):
    from app.routers import interview as interview_router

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

    response = authenticated_client.post(
        "/api/interview/transcribe",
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


def test_transcribe_audio_rejects_non_audio_file(authenticated_client):
    response = authenticated_client.post(
        "/api/interview/transcribe",
        files={
            "audio": (
                "document.txt",
                b"some text",
                "text/plain",
            )
        },
    )

    assert response.status_code == 415


def test_transcribe_audio_rejects_empty_file(authenticated_client):
    response = authenticated_client.post(
        "/api/interview/transcribe",
        files={
            "audio": (
                "empty.webm",
                b"",
                "audio/webm",
            )
        },
    )

    assert response.status_code == 400


def test_transcribe_audio_rejects_files_over_10_mb(authenticated_client):
    response = authenticated_client.post(
        "/api/interview/transcribe",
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
    authenticated_client,
    monkeypatch,
):
    from app.routers import interview as interview_router
    from app.routers.interview import TranscriptionServiceError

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

    response = authenticated_client.post(
        "/api/interview/transcribe",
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


def test_transcribe_audio_rate_limit_returns_429(
    authenticated_client,
    monkeypatch,
):
    from app.routers import interview as interview_router
    from app.services.rate_limit_service import RateLimitExceeded

    def reject_request(**kwargs):
        raise RateLimitExceeded("Rate limit exceeded.")

    monkeypatch.setattr(
        interview_router,
        "check_rate_limit",
        reject_request,
    )

    response = authenticated_client.post(
        "/api/interview/transcribe",
        files={
            "audio": (
                "recording.webm",
                b"fake audio data",
                "audio/webm",
            )
        },
    )

    assert response.status_code == 429
    assert response.json()["detail"] == (
        "Too many requests. Please try again later."
    )
    assert response.headers["Retry-After"] == "3600"
