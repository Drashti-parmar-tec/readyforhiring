
import json
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.services import feedback_service
from app.services.feedback_service import (
    FeedbackServiceError,
    generate_interview_feedback,
)

INTERVIEW_ID = uuid4()

RESUME_TEXT = """
Python developer with experience in backend development,
REST APIs, databases, and software testing.
"""


def valid_feedback_response() -> str:
    return json.dumps(
        {
            "overall_score": 78,
            "strengths": [
                "Demonstrates understanding of REST APIs",
                "Explains basic testing practices",
            ],
            "improvements": [
                "Provide more specific technical examples",
                "Explain production security in greater detail",
            ],
            "summary": (
                "The candidate demonstrates a good foundation in "
                "backend development but needs more detailed practical explanations."
            ),
            "round_feedback": [
                {
                    "round_number": 1,
                    "score": 80,
                    "strengths": ["Communicates background clearly"],
                    "improvements": ["Give more detailed examples"],
                    "summary": "A good introduction and explanation of experience.",
                },
                {
                    "round_number": 2,
                    "score": 76,
                    "strengths": ["Shows understanding of projects"],
                    "improvements": ["Explain technical decisions more clearly"],
                    "summary": "Demonstrates practical project knowledge.",
                },
                {
                    "round_number": 3,
                    "score": 78,
                    "strengths": ["Understands basic programming logic"],
                    "improvements": ["Practice problem-solving explanations"],
                    "summary": "Shows a reasonable foundation in programming logic.",
                },
            ],
        }
    )


def mock_groq_client(responses: list[str | None]):
    completions = [
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=response)
                )
            ]
        )
        for response in responses
    ]

    create = Mock(side_effect=completions)

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=create)
        )
    )

    return client, create


def sample_turns() -> list[dict[str, str]]:
    return [
        {
            "question": f"Interview question {number}",
            "answer": f"Candidate answer {number}",
        }
        for number in range(1, 7)
    ]


def configure_feedback_service(monkeypatch, client):
    monkeypatch.setattr(
        feedback_service,
        "get_settings",
        lambda: SimpleNamespace(GROQ_MODEL_FAST="test-model"),
    )

    monkeypatch.setattr(
        feedback_service,
        "get_groq_client",
        lambda: client,
    )

    monkeypatch.setattr(
        feedback_service,
        "call_with_rate_limit_retry",
        lambda operation: operation(),
    )

    monkeypatch.setattr(
        feedback_service,
        "build_feedback_prompts",
        lambda **kwargs: ("system prompt", "feedback prompt"),
    )


def test_generates_valid_feedback(monkeypatch):
    client, create = mock_groq_client(
        [valid_feedback_response()]
    )
    configure_feedback_service(monkeypatch, client)

    result = generate_interview_feedback(
        interview_id=INTERVIEW_ID,
        resume_text=RESUME_TEXT,
        interview_turns=sample_turns(),
    )

    assert result.interview_id == INTERVIEW_ID
    assert result.overall_score == 78
    assert len(result.strengths) >= 1
    assert len(result.improvements) >= 1

    assert len(result.round_feedback) == 3
    assert [item.round_number for item in result.round_feedback] == [
        1,
        2,
        3,
    ]

    create.assert_called_once()


def test_rejects_invalid_feedback_and_retries(monkeypatch):
    client, create = mock_groq_client(
        [
            '{"overall_score": 150}',
            valid_feedback_response(),
        ]
    )
    configure_feedback_service(monkeypatch, client)

    result = generate_interview_feedback(
        interview_id=INTERVIEW_ID,
        resume_text=RESUME_TEXT,
        interview_turns=sample_turns(),
    )

    assert result.overall_score == 78
    assert create.call_count == 2


def test_fails_after_invalid_feedback_retry(monkeypatch):
    client, create = mock_groq_client(
        [
            '{"overall_score": 150}',
            '{"overall_score": 150}',
        ]
    )
    configure_feedback_service(monkeypatch, client)

    with pytest.raises(
        FeedbackServiceError,
        match="could not generate valid interview feedback",
    ):
        generate_interview_feedback(
            interview_id=INTERVIEW_ID,
            resume_text=RESUME_TEXT,
            interview_turns=sample_turns(),
        )

    assert create.call_count == 2


def test_fails_when_model_is_not_configured(monkeypatch):
    monkeypatch.setattr(
        feedback_service,
        "get_settings",
        lambda: SimpleNamespace(GROQ_MODEL_FAST=""),
    )

    with pytest.raises(
        FeedbackServiceError,
        match="not configured",
    ):
        generate_interview_feedback(
            interview_id=INTERVIEW_ID,
            resume_text=RESUME_TEXT,
            interview_turns=sample_turns(),
        )


def test_rejects_incomplete_interview(monkeypatch):
    client, _ = mock_groq_client(
        [valid_feedback_response()]
    )
    configure_feedback_service(monkeypatch, client)

    monkeypatch.setattr(
        feedback_service,
        "build_feedback_prompts",
        Mock(side_effect=ValueError("six interview turns are required")),
    )

    with pytest.raises(
        FeedbackServiceError,
        match="incomplete",
    ):
        generate_interview_feedback(
            interview_id=INTERVIEW_ID,
            resume_text=RESUME_TEXT,
            interview_turns=sample_turns()[:3],
        )
