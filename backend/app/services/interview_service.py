import json
from collections.abc import Callable

from groq import BadRequestError
from pydantic import ValidationError

from app.config import get_settings
from app.prompts.interviewer import (
    build_interviewer_prompts,
    build_round_plan_prompt,
)
from app.schemas import InterviewQuestionResponse
from app.services.groq_client import (
    call_with_rate_limit_retry,
    get_groq_client,
)

MAX_OUTPUT_RETRIES = 1
MIN_ROUND_QUESTIONS = 3
MAX_ROUND_QUESTIONS = 8


class InterviewServiceError(Exception):
    """Raised when an interview plan or question cannot be generated."""


def _request_and_validate_json[T](
    system_prompt: str,
    user_prompt: str,
    validator: Callable[[str], T],
) -> T:
    """Request JSON from Groq and retry once if its output is invalid."""

    settings = get_settings()

    if not settings.GROQ_MODEL_FAST:
        raise InterviewServiceError("GROQ_MODEL_FAST is not configured.")

    client = get_groq_client()
    last_error: Exception | None = None

    for attempt in range(MAX_OUTPUT_RETRIES + 1):
        current_user_prompt = user_prompt

        if attempt > 0:
            current_user_prompt += (
                "\n\nYour previous response was invalid. "
                "Return corrected JSON only, with all required fields "
                "and exact values requested."
            )

        try:
            completion = call_with_rate_limit_retry(
                lambda prompt=current_user_prompt: client.chat.completions.create(
                    model=settings.GROQ_MODEL_FAST,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.2,
                    max_completion_tokens=1000,
                    reasoning_effort="low",
                    include_reasoning=False,
                )
            )

            response_text = completion.choices[0].message.content

            if not response_text:
                raise ValueError("Groq returned an empty response.")

            return validator(response_text)

        except (ValidationError, ValueError, TypeError, BadRequestError) as exc:
            last_error = exc

    raise InterviewServiceError(
        "The AI could not generate a valid response. Please try again."
    ) from last_error


def _validate_round_question_count(response_text: str) -> int:
    """Validate the AI's question count for one round."""

    result = json.loads(response_text)

    if not isinstance(result, dict):
        raise TypeError("AI returned an invalid round plan.")

    total_questions = result.get("total_questions")

    # bool is a subclass of int in Python, so reject it explicitly.
    if isinstance(total_questions, bool) or not isinstance(total_questions, int):
        raise TypeError("AI returned a non-integer question count.")

    if not MIN_ROUND_QUESTIONS <= total_questions <= MAX_ROUND_QUESTIONS:
        raise ValueError("AI returned a question count outside the allowed range.")

    return total_questions


def generate_round_question_count(
    resume_text: str,
    round_number: int,
    previous_turns: list[dict[str, str]],
) -> int:
    """Ask the AI to choose and validate the count for the current round."""

    try:
        system_prompt, user_prompt = build_round_plan_prompt(
            resume_text=resume_text,
            round_number=round_number,
            previous_turns=previous_turns,
        )
        return _request_and_validate_json(
            system_prompt,
            user_prompt,
            _validate_round_question_count,
        )
    except (ValidationError, ValueError, TypeError) as exc:
        raise InterviewServiceError(
            "The AI could not create a valid question plan for this round. "
            "Please try again."
        ) from exc


def validate_interview_question(
    response_text: str,
    question_number: int,
    total_questions: int,
    round_number: int,
) -> InterviewQuestionResponse:
    """Parse and validate one AI-generated interview question."""

    result = InterviewQuestionResponse.model_validate_json(response_text)

    if result.question_number != question_number:
        raise ValueError("AI returned an incorrect question number.")

    if result.total_questions != total_questions:
        raise ValueError("AI returned an incorrect total question count.")

    if result.round_number != round_number:
        raise ValueError("AI returned an incorrect round number.")

    return result


def generate_interview_question(
    resume_text: str,
    round_number: int,
    question_number: int,
    total_questions: int,
    previous_turns: list[dict[str, str]],
) -> InterviewQuestionResponse:
    """Generate one validated, resume-based question for the current round."""

    if not MIN_ROUND_QUESTIONS <= total_questions <= MAX_ROUND_QUESTIONS:
        raise InterviewServiceError("The saved round question count is invalid.")

    if not 1 <= question_number <= total_questions:
        raise InterviewServiceError("The current question number is invalid.")

    try:
        system_prompt, user_prompt = build_interviewer_prompts(
            resume_text=resume_text,
            round_number=round_number,
            question_number=question_number,
            total_questions=total_questions,
            previous_turns=previous_turns,
        )

        return _request_and_validate_json(
            system_prompt,
            user_prompt,
            lambda response_text: validate_interview_question(
                response_text=response_text,
                question_number=question_number,
                total_questions=total_questions,
                round_number=round_number,
            ),
        )

    except (ValidationError, ValueError, TypeError) as exc:
        raise InterviewServiceError(
            "The AI could not generate a valid interview question. Please try again."
        ) from exc
