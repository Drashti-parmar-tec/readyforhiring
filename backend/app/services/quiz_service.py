"""Generate and validate final assessments for learning courses."""

import json
import logging
from typing import Any

from groq import BadRequestError

from app.config import get_settings
from app.prompts.quiz import build_quiz_generation_prompt
from app.services.groq_client import (
    call_with_rate_limit_retry,
    get_groq_client,
)

logger = logging.getLogger(__name__)

QUIZ_QUESTION_COUNT = 10
QUIZ_OPTION_COUNT = 4


class QuizServiceError(Exception):
    """Raised when a course assessment cannot be generated or validated."""


def _validate_quiz(data: Any) -> dict[str, Any]:
    """Validate the quiz structure and keep its answer key server-side."""
    if not isinstance(data, dict):
        raise QuizServiceError("The AI returned an invalid quiz format.")

    title = data.get("title")
    instructions = data.get("instructions")
    questions = data.get("questions")

    if not isinstance(title, str) or not title.strip():
        raise QuizServiceError("The generated quiz has no valid title.")

    if not isinstance(instructions, str) or not instructions.strip():
        raise QuizServiceError("The generated quiz has no valid instructions.")

    if not isinstance(questions, list) or len(questions) != QUIZ_QUESTION_COUNT:
        raise QuizServiceError(
            f"The generated quiz must contain exactly {QUIZ_QUESTION_COUNT} questions."
        )

    seen_numbers: set[int] = set()

    for question in questions:
        if not isinstance(question, dict):
            raise QuizServiceError("The AI returned an invalid quiz question.")

        number = question.get("question_number")
        if (
            not isinstance(number, int)
            or isinstance(number, bool)
            or number < 1
            or number > QUIZ_QUESTION_COUNT
            or number in seen_numbers
        ):
            raise QuizServiceError("The quiz contains an invalid question number.")
        seen_numbers.add(number)

        prompt = question.get("question")
        if not isinstance(prompt, str) or not prompt.strip():
            raise QuizServiceError("A quiz question has no valid question text.")

        options = question.get("options")
        if (
            not isinstance(options, list)
            or len(options) != QUIZ_OPTION_COUNT
            or any(not isinstance(option, str) or not option.strip() for option in options)
        ):
            raise QuizServiceError(
                "Each quiz question must contain exactly four non-empty options."
            )

        if len({option.strip() for option in options}) != QUIZ_OPTION_COUNT:
            raise QuizServiceError("A quiz question contains duplicate options.")

        correct_option = question.get("correct_option")
        if (
            not isinstance(correct_option, int)
            or isinstance(correct_option, bool)
            or correct_option not in range(QUIZ_OPTION_COUNT)
        ):
            raise QuizServiceError("A quiz question has an invalid answer key.")

        explanation = question.get("explanation")
        if not isinstance(explanation, str) or not explanation.strip():
            raise QuizServiceError(
                "A quiz question is missing its answer explanation."
            )

    if seen_numbers != set(range(1, QUIZ_QUESTION_COUNT + 1)):
        raise QuizServiceError("The quiz question numbers must run from 1 to 10.")

    return data


def generate_course_quiz(course_content: dict[str, Any]) -> dict[str, Any]:
    """Generate a validated final quiz from the saved course content.

    The returned object includes correct_option values. Callers must persist
    the full object on the backend and send only title, instructions, question
    text, and options to the learner.
    """
    if not isinstance(course_content, dict) or not course_content:
        raise ValueError("Valid course content is required to generate a quiz.")

    settings = get_settings()
    if not settings.GROQ_MODEL_FAST:
        raise QuizServiceError("GROQ_MODEL_FAST is not configured.")

    prompt = build_quiz_generation_prompt(course_content)
    client = get_groq_client()

    try:
        completion = call_with_rate_limit_retry(
            lambda: client.chat.completions.create(
                model=settings.GROQ_MODEL_FAST,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You create accurate course assessments. "
                            "Return only valid JSON matching the requested structure."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_completion_tokens=5000,
                response_format={"type": "json_object"},
            )
        )

        if not completion.choices:
            raise QuizServiceError("The AI returned no quiz.")

        response_text = completion.choices[0].message.content
        if not response_text or not response_text.strip():
            raise QuizServiceError("The AI returned an empty quiz.")

        try:
            return _validate_quiz(json.loads(response_text))
        except json.JSONDecodeError as exc:
            raise QuizServiceError(
                "The AI returned invalid quiz JSON. Please try again."
            ) from exc

    except BadRequestError as exc:
        logger.error(
            "Groq rejected quiz generation (HTTP %s): %s",
            exc.status_code,
            exc.message,
        )
        raise QuizServiceError(
            "The AI rejected the quiz-generation request. "
            "Check the backend terminal for the Groq diagnostic message."
        ) from exc
    except QuizServiceError:
        raise
    except Exception:
        logger.exception("Unexpected error during quiz generation.")
        raise QuizServiceError(
            "The quiz generator is temporarily unavailable. "
            "Check the backend terminal for details."
        ) from None
