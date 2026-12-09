import logging
from typing import Any

from app.config import get_settings
from app.services.groq_client import (
    call_with_rate_limit_retry,
    get_groq_client,
)

logger = logging.getLogger(__name__)


class TranscriptionServiceError(Exception):
    """Raised when audio transcription fails."""


def _get_response_field(response: Any, field: str) -> Any:
    """Read a field from either an SDK object or a dictionary response."""

    if isinstance(response, dict):
        return response.get(field)
    return getattr(response, field, None)


def transcribe_audio(
    audio_data: bytes,
    filename: str,
) -> str:
    """Convert uploaded audio into text using Groq Whisper."""

    if not audio_data:
        raise TranscriptionServiceError("The uploaded audio file is empty.")

    settings = get_settings()
    model = settings.GROQ_MODEL_STT.strip()

    if not model:
        logger.error("Speech-to-text is not configured on the server.")
        raise TranscriptionServiceError(
            "Speech-to-text is not configured on the server."
        )

    try:
        client = get_groq_client()

        result = call_with_rate_limit_retry(
            lambda: client.audio.transcriptions.create(
                file=(filename, audio_data),
                model=model,
                response_format="json",
            )
        )

        transcription = result.text.strip()

        if not transcription:
            raise TranscriptionServiceError(
                "No speech could be detected in the audio."
            )

        return transcription

    except TranscriptionServiceError:
        raise

    except Exception:
        logger.exception(
            "Groq audio transcription failed. Model: %s",
            model,
        )
        raise TranscriptionServiceError(
            "Could not transcribe the audio. Please try again."
        ) from None


def transcribe_audio_with_timestamps(
    audio_data: bytes,
    filename: str,
) -> dict[str, Any]:
    """
    Transcribe audio and return word-level timestamps plus audio duration.

    This richer result is intended for later speaking-pattern analysis. The
    existing transcribe_audio() function remains unchanged for the current API.
    """

    if not audio_data:
        raise TranscriptionServiceError("The uploaded audio file is empty.")

    settings = get_settings()
    model = settings.GROQ_MODEL_STT.strip()

    if not model:
        logger.error("Speech-to-text is not configured on the server.")
        raise TranscriptionServiceError(
            "Speech-to-text is not configured on the server."
        )

    try:
        client = get_groq_client()

        result = call_with_rate_limit_retry(
            lambda: client.audio.transcriptions.create(
                file=(filename, audio_data),
                model=model,
                response_format="verbose_json",
                timestamp_granularities=["word"],
            )
        )

        transcription = (_get_response_field(result, "text") or "").strip()

        if not transcription:
            raise TranscriptionServiceError(
                "No speech could be detected in the audio."
            )

        raw_words = _get_response_field(result, "words") or []
        words: list[dict[str, Any]] = []

        for item in raw_words:
            word = _get_response_field(item, "word")
            start = _get_response_field(item, "start")
            end = _get_response_field(item, "end")

            if word is None or start is None or end is None:
                continue

            try:
                start_time = float(start)
                end_time = float(end)
            except (TypeError, ValueError):
                continue

            if start_time < 0 or end_time < start_time:
                continue

            words.append(
                {
                    "word": str(word),
                    "start": start_time,
                    "end": end_time,
                }
            )

        raw_duration = _get_response_field(result, "duration")
        try:
            duration = float(raw_duration) if raw_duration is not None else None
        except (TypeError, ValueError):
            duration = None

        if duration is not None and duration <= 0:
            duration = None

        return {
            "text": transcription,
            "duration": duration,
            "words": words,
        }

    except TranscriptionServiceError:
        raise

    except Exception:
        logger.exception(
            "Groq timestamped audio transcription failed. Model: %s",
            model,
        )
        raise TranscriptionServiceError(
            "Could not analyse the audio recording. Please try again."
        ) from None
