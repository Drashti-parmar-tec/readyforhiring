
import json
from uuid import UUID

from groq import BadRequestError
from pydantic import ValidationError

from app.config import get_settings
from app.prompts.feedback import (
    build_feedback_prompts,
    build_round_review_prompts,
)
from app.schemas import InterviewFeedbackResponse
from app.services.groq_client import (
    call_with_rate_limit_retry,
    get_groq_client,
)

MAX_OUTPUT_RETRIES = 1


class FeedbackServiceError(Exception):
    """Raised when interview feedback cannot be generated."""


def _validate_round_review_response(
    response_text: str,
    round_number: int,
) -> dict:
    """Validate the AI's evaluation of one completed interview round."""

    review = json.loads(response_text)

    if not isinstance(review, dict):
        raise TypeError("Groq returned an invalid round review format.")

    if review.get("round_number") != round_number:
        raise ValueError("AI returned the wrong round number.")

    score = review.get("score")

    if (
        not isinstance(score, int)
        or isinstance(score, bool)
        or not 0 <= score <= 100
    ):
        raise ValueError("Round score must be an integer from 0 to 100.")

    eligible = review.get("eligible_for_next_round")

    if round_number in (1, 2):
        if not isinstance(eligible, bool):
            raise ValueError("AI must provide an eligibility decision.")
    elif eligible is not None:
        raise ValueError("Round 3 must not have a next-round eligibility decision.")

    for field in ("overview", "interviewer_message"):
        if not isinstance(review.get(field), str) or not review[field].strip():
            raise ValueError(f"Round review must include {field}.")

    for field in ("strengths", "weaknesses", "improvements"):
        items = review.get(field)

        if (
            not isinstance(items, list)
            or not items
            or any(not isinstance(item, str) or not item.strip() for item in items)
        ):
            raise ValueError(f"Round review must include valid {field}.")

    return review


def generate_round_review(
    resume_text: str,
    round_number: int,
    interview_turns: list[dict],
) -> dict:
    """Generate an individual performance and eligibility review."""

    settings = get_settings()

    if not settings.GROQ_MODEL_FAST:
        raise FeedbackServiceError("GROQ_MODEL_FAST is not configured.")

    try:
        system_prompt, user_prompt = build_round_review_prompts(
            resume_text=resume_text,
            round_number=round_number,
            interview_turns=interview_turns,
        )
    except ValueError as exc:
        raise FeedbackServiceError(
            "The interview round data is incomplete and cannot be evaluated."
        ) from exc

    client = get_groq_client()
    last_error: Exception | None = None

    for attempt in range(MAX_OUTPUT_RETRIES + 1):
        current_user_prompt = user_prompt

        if attempt > 0:
            current_user_prompt += (
                "\n\nYour previous response was invalid. Return corrected JSON. "
                "Include the correct round number, integer score from 0 to 100, "
                "eligibility as a boolean for rounds 1 and 2 or null for round 3, "
                "a non-empty overview, strengths, weaknesses, improvements, "
                "and interviewer_message. Return JSON only."
            )

        try:
            completion = call_with_rate_limit_retry(
                lambda prompt=current_user_prompt: client.chat.completions.create(
                    model=settings.GROQ_MODEL_FAST,
                    messages=[
                        {
                            "role": "system",
                            "content": system_prompt,
                        },
                        {
                            "role": "user",
                            "content": prompt,
                        },
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.2,
                    max_completion_tokens=2000,
                    reasoning_effort="low",
                    include_reasoning=False,
                )
            )

            response_text = completion.choices[0].message.content

            if not response_text:
                raise ValueError("Groq returned an empty round review.")

            return _validate_round_review_response(
                response_text=response_text,
                round_number=round_number,
            )

        except (ValidationError, ValueError, TypeError, BadRequestError) as exc:
            last_error = exc

    raise FeedbackServiceError(
        "The AI could not generate a valid round review. Please try again."
    ) from last_error


def _validate_feedback_response(
    response_text: str,
    interview_id: UUID,
) -> InterviewFeedbackResponse:
    """Parse feedback and ensure it contains feedback for all three rounds."""

    feedback_data = json.loads(response_text)

    if not isinstance(feedback_data, dict):
        raise TypeError("Groq returned an invalid feedback format.")

    feedback_data["interview_id"] = str(interview_id)
    feedback = InterviewFeedbackResponse.model_validate(feedback_data)

    round_numbers = [item.round_number for item in feedback.round_feedback]

    if len(round_numbers) != 3 or set(round_numbers) != {1, 2, 3}:
        raise ValueError("AI feedback must contain exactly one result per round.")

    return feedback


def generate_interview_feedback(
    interview_id: UUID,
    resume_text: str,
    interview_turns: list[dict[str, str]],
) -> InterviewFeedbackResponse:
    """Generate and validate overall and round-wise interview feedback."""

    settings = get_settings()

    if not settings.GROQ_MODEL_FAST:
        raise FeedbackServiceError("GROQ_MODEL_FAST is not configured.")

    try:
        system_prompt, user_prompt = build_feedback_prompts(
            resume_text=resume_text,
            interview_turns=interview_turns,
        )
    except ValueError as exc:
        raise FeedbackServiceError(
            "The interview data is incomplete and cannot be evaluated."
        ) from exc

    client = get_groq_client()
    last_error: Exception | None = None

    for attempt in range(MAX_OUTPUT_RETRIES + 1):
        current_user_prompt = user_prompt

        if attempt > 0:
            current_user_prompt += (
                "\n\nYour previous response was invalid. "
                "Return corrected JSON with an integer overall score, "
                "at least one overall strength and improvement, a specific "
                "summary, and exactly three round_feedback entries for "
                "rounds 1, 2, and 3. Each round must include an integer "
                "score, at least one strength, at least one improvement, "
                "and a specific summary."
            )

        try:
            completion = call_with_rate_limit_retry(
                lambda prompt=current_user_prompt: client.chat.completions.create(
                    model=settings.GROQ_MODEL_FAST,
                    messages=[
                        {
                            "role": "system",
                            "content": system_prompt,
                        },
                        {
                            "role": "user",
                            "content": prompt,
                        },
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.2,
                    max_completion_tokens=3000,
                    reasoning_effort="low",
                    include_reasoning=False,
                )
            )

            response_text = completion.choices[0].message.content

            if not response_text:
                raise ValueError("Groq returned an empty response.")

            return _validate_feedback_response(
                response_text=response_text,
                interview_id=interview_id,
            )

        except (ValidationError, ValueError, TypeError, BadRequestError) as exc:
            last_error = exc

    raise FeedbackServiceError(
        "The AI could not generate valid interview feedback. Please try again."
    ) from last_error
