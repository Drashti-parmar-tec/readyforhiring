
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.services import interview_service
from app.services.interview_service import (
    InterviewServiceError,
    generate_interview_question,
    generate_round_question_count,
    validate_interview_question,
)


def valid_response(
    question_number: int = 1,
    total_questions: int = 6,
    round_number: int = 1,
) -> str:
    return json.dumps(
        {
            "question": "Tell me about a software project you worked on.",
            "question_type": "technical",
            "question_number": question_number,
            "total_questions": total_questions,
            "round_number": round_number,
        }
    )


def mock_groq_client(*responses):
    """Create a mock Groq client with the supplied responses."""
    completions = []

    for response_text in responses:
        completions.append(
            SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content=response_text)
                    )
                ]
            )
        )

    create = Mock(side_effect=completions)

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=create)
        )
    )

    return client, create


def configure_groq(monkeypatch, client):
    """Configure the service to use a fake Groq client."""
    monkeypatch.setattr(
        interview_service,
        "get_settings",
        lambda: SimpleNamespace(GROQ_MODEL_FAST="test-model"),
    )

    monkeypatch.setattr(
        interview_service,
        "get_groq_client",
        lambda: client,
    )

    monkeypatch.setattr(
        interview_service,
        "call_with_rate_limit_retry",
        lambda operation: operation(),
    )


def test_valid_interview_question():
    result = validate_interview_question(
        response_text=valid_response(),
        question_number=1,
        total_questions=6,
        round_number=1,
    )

    assert result.question_number == 1
    assert result.total_questions == 6
    assert result.round_number == 1
    assert result.question_type == "technical"


def test_rejects_incorrect_question_number():
    with pytest.raises(ValueError, match="incorrect question number"):
        validate_interview_question(
            response_text=valid_response(question_number=2),
            question_number=1,
            total_questions=6,
            round_number=1,
        )


def test_rejects_incorrect_total_questions():
    with pytest.raises(ValueError, match="incorrect total question count"):
        validate_interview_question(
            response_text=valid_response(total_questions=5),
            question_number=1,
            total_questions=6,
            round_number=1,
        )


def test_rejects_incorrect_round_number():
    with pytest.raises(ValueError, match="incorrect round number"):
        validate_interview_question(
            response_text=valid_response(round_number=2),
            question_number=1,
            total_questions=6,
            round_number=1,
        )


def test_rejects_malformed_json():
    with pytest.raises(ValidationError):
        validate_interview_question(
            response_text="{invalid json}",
            question_number=1,
            total_questions=6,
            round_number=1,
        )


def test_generates_question_with_groq(monkeypatch):
    client, create = mock_groq_client(valid_response())
    configure_groq(monkeypatch, client)

    monkeypatch.setattr(
        interview_service,
        "build_interviewer_prompts",
        lambda **kwargs: ("system prompt", "user prompt"),
    )

    result = generate_interview_question(
        resume_text="Python developer with experience in web applications.",
        round_number=1,
        question_number=1,
        total_questions=6,
        previous_turns=[],
    )

    assert result.question_number == 1
    assert result.total_questions == 6
    assert result.round_number == 1

    create.assert_called_once()

    call_kwargs = create.call_args.kwargs
    assert call_kwargs["model"] == "test-model"
    assert call_kwargs["response_format"] == {"type": "json_object"}


def test_retries_invalid_ai_response(monkeypatch):
    client, create = mock_groq_client(
        valid_response(question_number=2),
        valid_response(question_number=1),
    )
    configure_groq(monkeypatch, client)

    monkeypatch.setattr(
        interview_service,
        "build_interviewer_prompts",
        lambda **kwargs: ("system prompt", "user prompt"),
    )

    result = generate_interview_question(
        resume_text="Python developer with experience in web applications.",
        round_number=1,
        question_number=1,
        total_questions=6,
        previous_turns=[],
    )

    assert result.question_number == 1
    assert create.call_count == 2


def test_fails_when_model_is_not_configured(monkeypatch):
    monkeypatch.setattr(
        interview_service,
        "get_settings",
        lambda: SimpleNamespace(GROQ_MODEL_FAST=""),
    )

    with pytest.raises(
        InterviewServiceError,
        match="GROQ_MODEL_FAST is not configured",
    ):
        generate_interview_question(
            resume_text="Python developer.",
            round_number=1,
            question_number=1,
            total_questions=6,
            previous_turns=[],
        )


def test_rejects_invalid_total_question_count():
    with pytest.raises(
        InterviewServiceError,
        match="saved round question count is invalid",
    ):
        generate_interview_question(
            resume_text="Python developer.",
            round_number=1,
            question_number=1,
            total_questions=2,
            previous_turns=[],
        )


def test_rejects_question_number_outside_round():
    with pytest.raises(
        InterviewServiceError,
        match="current question number is invalid",
    ):
        generate_interview_question(
            resume_text="Python developer.",
            round_number=1,
            question_number=7,
            total_questions=6,
            previous_turns=[],
        )


def test_generates_round_question_count(monkeypatch):
    client, create = mock_groq_client(
        json.dumps({"total_questions": 5})
    )
    configure_groq(monkeypatch, client)

    monkeypatch.setattr(
        interview_service,
        "build_round_plan_prompt",
        lambda **kwargs: ("system prompt", "round plan prompt"),
    )

    result = generate_round_question_count(
        resume_text="Python developer with web development experience.",
        round_number=1,
        previous_turns=[],
    )

    assert result == 5
    create.assert_called_once()


def test_retries_invalid_round_question_count(monkeypatch):
    client, create = mock_groq_client(
        json.dumps({"total_questions": 20}),
        json.dumps({"total_questions": 4}),
    )
    configure_groq(monkeypatch, client)

    monkeypatch.setattr(
        interview_service,
        "build_round_plan_prompt",
        lambda **kwargs: ("system prompt", "round plan prompt"),
    )

    result = generate_round_question_count(
        resume_text="Python developer.",
        round_number=2,
        previous_turns=[],
    )

    assert result == 4
    assert create.call_count == 2
