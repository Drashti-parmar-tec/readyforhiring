"""Generate and persist AI-created learning courses."""

import json
import logging
from typing import Any
from uuid import UUID

from groq import BadRequestError, RateLimitError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Course
from app.prompts.course import build_course_generation_prompt
from app.services.groq_client import (
    call_with_rate_limit_retry,
    get_groq_client,
)

logger = logging.getLogger(__name__)

MAX_COURSE_NAME_LENGTH = 150


class CourseServiceError(Exception):
    """Raised when a course cannot be generated or saved."""


def _validate_course_content(data: Any) -> dict:
    """Validate the minimum structure required by the course reader."""
    if not isinstance(data, dict):
        raise CourseServiceError("The AI returned an invalid course format.")

    required_strings = ("title", "description", "difficulty")
    for field in required_strings:
        if not isinstance(data.get(field), str) or not data[field].strip():
            raise CourseServiceError(
                f"The generated course is missing a valid {field}."
            )

    modules = data.get("modules")
    if not isinstance(modules, list) or not modules:
        raise CourseServiceError("The generated course has no learning modules.")

    for module in modules:
        if not isinstance(module, dict):
            raise CourseServiceError("The AI returned an invalid course module.")

        lessons = module.get("lessons")
        if not isinstance(lessons, list) or not lessons:
            raise CourseServiceError("A course module has no lessons.")

        for lesson in lessons:
            if not isinstance(lesson, dict):
                raise CourseServiceError("The AI returned an invalid lesson.")

            for field in ("title", "content"):
                if not isinstance(lesson.get(field), str) or not lesson[field].strip():
                    raise CourseServiceError(
                        f"A generated lesson is missing valid {field} content."
                    )

    return data


def generate_course(
    db: Session,
    user_id: UUID,
    course_name: str,
) -> Course:
    """Generate a course with Groq, validate it, and save it."""
    cleaned_name = course_name.strip()

    if not cleaned_name:
        raise ValueError("Course name cannot be empty.")

    if len(cleaned_name) > MAX_COURSE_NAME_LENGTH:
        raise ValueError(
            f"Course name cannot exceed {MAX_COURSE_NAME_LENGTH} characters."
        )

    settings = get_settings()
    if not settings.GROQ_MODEL_FAST:
        raise CourseServiceError("GROQ_MODEL_FAST is not configured.")

    prompt = build_course_generation_prompt(cleaned_name)
    client = get_groq_client()

    try:
        completion = call_with_rate_limit_retry(
            lambda: client.chat.completions.create(
                model=settings.GROQ_MODEL_FAST,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You create accurate educational courses. "
                            "Return only valid JSON matching the requested structure."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_completion_tokens=3500,
            )
        )

        if not completion.choices:
            raise CourseServiceError("The AI returned no course.")

        choice = completion.choices[0]
        response_text = choice.message.content

        # Log generation metadata only; never log the full generated course.
        logger.info(
            "Course generation metadata: finish_reason=%s, response_chars=%s, "
            "completion_tokens=%s, prompt_tokens=%s.",
            choice.finish_reason,
            len(response_text or ""),
            getattr(completion.usage, "completion_tokens", None),
            getattr(completion.usage, "prompt_tokens", None),
        )

        if not response_text or not response_text.strip():
            raise CourseServiceError("The AI returned an empty course.")

        try:
            parsed_content = json.loads(response_text)
        except json.JSONDecodeError as exc:
            logger.warning(
                "Groq returned malformed course JSON (line=%s, column=%s).",
                exc.lineno,
                exc.colno,
            )
            raise CourseServiceError(
                "The AI returned malformed course data. Please try again."
            ) from exc

        course_content = _validate_course_content(parsed_content)

    except RateLimitError as exc:
        # The shared retry helper has already attempted its configured retries.
        # Keep provider quota details in backend logs, not in the frontend response.
        logger.warning(
            "Groq course generation rate-limited (HTTP %s): %s",
            exc.status_code,
            exc.message,
        )
        raise CourseServiceError(
            "Course generation is temporarily rate-limited by the AI provider. "
            "Wait about 30 seconds and try again."
        ) from exc
    except BadRequestError as exc:
        # Log the provider's diagnostic message on the backend only.
        # Never return provider details or credentials to the frontend.
        logger.error(
            "Groq rejected course generation (HTTP %s): %s",
            exc.status_code,
            exc.message,
        )
        raise CourseServiceError(
            "The AI rejected the course-generation request. Check the backend "
            "terminal for the Groq diagnostic message."
        ) from exc
    except CourseServiceError:
        raise
    except Exception:
        logger.exception("Unexpected error during course generation.")
        raise CourseServiceError(
            "The course generator is temporarily unavailable. "
            "Check the backend terminal for details."
        ) from None

    try:
        course = Course(
            user_id=user_id,
            title=course_content["title"].strip(),
            description=course_content["description"].strip(),
            difficulty=course_content["difficulty"].strip(),
            estimated_hours=max(1, int(course_content.get("estimated_hours", 1))),
            target_audience=course_content.get("target_audience"),
            course_content=course_content,
        )
        db.add(course)
        db.commit()
        db.refresh(course)
        return course

    except Exception as exc:
        db.rollback()
        raise CourseServiceError("The generated course could not be saved.") from exc
