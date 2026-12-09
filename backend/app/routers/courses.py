"""Learning Academy API routes."""

# FastAPI dependency injection intentionally uses Depends() in parameter defaults.
# ruff: noqa: B008

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import Course, CourseEnrollment, User
from app.services.course_service import CourseServiceError, generate_course
from app.services.quiz_service import QuizServiceError, generate_course_quiz

router = APIRouter(prefix="/api/courses", tags=["Learning Academy"])


class GenerateCourseRequest(BaseModel):
    course_name: str = Field(min_length=1, max_length=150)


class SubmitQuizRequest(BaseModel):
    answers: dict[int, int] = Field(
        description="Map question numbers (1-10) to selected option indexes (0-3)."
    )

    @field_validator("answers")
    @classmethod
    def validate_answers(cls, answers: dict[int, int]) -> dict[int, int]:
        if set(answers) != set(range(1, 11)):
            raise ValueError("Submit exactly one answer for each question (1-10).")
        if any(
            not isinstance(option, int)
            or isinstance(option, bool)
            or option not in range(4)
            for option in answers.values()
        ):
            raise ValueError("Each answer must be an option index from 0 to 3.")
        return answers


def _public_quiz(quiz: dict) -> dict:
    """Remove answer keys and explanations before returning quiz to a learner."""
    return {
        "title": quiz["title"],
        "instructions": quiz["instructions"],
        "questions": [
            {
                "question_number": question["question_number"],
                "question": question["question"],
                "options": question["options"],
            }
            for question in quiz["questions"]
        ],
    }


def _get_owned_course(
    db: Session,
    course_id: UUID,
    user_id: UUID,
) -> Course:
    """Return a course only when it belongs to the authenticated user."""
    course = db.scalar(
        select(Course).where(
            Course.id == course_id,
            Course.user_id == user_id,
        )
    )
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found.",
        )
    return course


def _get_or_create_enrollment(
    db: Session,
    course: Course,
    user_id: UUID,
) -> CourseEnrollment:
    enrollment = db.scalar(
        select(CourseEnrollment).where(
            CourseEnrollment.course_id == course.id,
            CourseEnrollment.user_id == user_id,
        )
    )

    if enrollment is None:
        enrollment = CourseEnrollment(
            course_id=course.id,
            user_id=user_id,
            completed_lessons=[],
            status="in_progress",
            quiz_score=None,
            quiz_total=None,
            passed=False,
        )
        db.add(enrollment)
        db.flush()

    return enrollment


def _course_summary(course: Course, enrollment: CourseEnrollment | None) -> dict:
    content = course.course_content or {}
    modules = content.get("modules", [])
    lesson_count = sum(
        len(module.get("lessons", []))
        for module in modules
        if isinstance(module, dict)
    )
    completed = enrollment.completed_lessons or [] if enrollment else []

    return {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "difficulty": course.difficulty,
        "estimated_hours": course.estimated_hours,
        "target_audience": course.target_audience,
        "module_count": len(modules),
        "lesson_count": lesson_count,
        "completed_lesson_count": len(completed),
        "status": enrollment.status if enrollment else "not_started",
        "created_at": course.created_at,
    }


@router.post(
    "/generate",
    status_code=status.HTTP_201_CREATED,
)
def create_course(
    request: GenerateCourseRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Generate a course for the authenticated user and enroll them."""
    try:
        course = generate_course(db, current_user.id, request.course_name)
        enrollment = _get_or_create_enrollment(db, course, current_user.id)
        db.commit()
        db.refresh(enrollment)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except CourseServiceError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The course was generated but enrollment could not be saved.",
        ) from None

    return {
        **_course_summary(course, enrollment),
        "course_content": course.course_content,
        "enrollment_id": enrollment.id,
    }


@router.get("/")
def list_my_courses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    """List courses created by the authenticated user."""
    courses = db.scalars(
        select(Course)
        .where(Course.user_id == current_user.id)
        .order_by(Course.created_at.desc())
    ).all()

    results = []
    for course in courses:
        enrollment = db.scalar(
            select(CourseEnrollment).where(
                CourseEnrollment.course_id == course.id,
                CourseEnrollment.user_id == current_user.id,
            )
        )
        results.append(_course_summary(course, enrollment))

    return results


@router.get("/{course_id}")
def get_course(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Get course content and progress for the authenticated user."""
    course = _get_owned_course(db, course_id, current_user.id)

    try:
        enrollment = _get_or_create_enrollment(db, course, current_user.id)
        db.commit()
        db.refresh(enrollment)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Course progress could not be loaded.",
        ) from None

    return {
        **_course_summary(course, enrollment),
        "course_content": course.course_content,
        "enrollment_id": enrollment.id,
        "completed_lessons": enrollment.completed_lessons or [],
        "quiz_score": enrollment.quiz_score,
        "quiz_total": enrollment.quiz_total,
        "passed": enrollment.passed,
        "completed_at": enrollment.completed_at,
    }


@router.post("/{course_id}/lessons/{lesson_number}/complete")
def complete_lesson(
    course_id: UUID,
    lesson_number: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Mark a lesson complete and update course completion status."""
    if lesson_number < 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Lesson number must be 1 or greater.",
        )

    course = _get_owned_course(db, course_id, current_user.id)
    content = course.course_content or {}
    lessons = [
        lesson
        for module in content.get("modules", [])
        if isinstance(module, dict)
        for lesson in module.get("lessons", [])
        if isinstance(lesson, dict)
    ]

    total_lessons = len(lessons)

    # The generated lesson_number is local to each module (usually 1 and 2),
    # so use the flattened course order as the unique progress number:
    # 1 = first lesson in the course, 2 = second, ... 8 = eighth.
    if lesson_number > total_lessons:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found in this course.",
        )

    try:
        enrollment = _get_or_create_enrollment(db, course, current_user.id)
        completed = list(enrollment.completed_lessons or [])
        if lesson_number not in completed:
            completed.append(lesson_number)

        enrollment.completed_lessons = sorted(completed)
        if len(enrollment.completed_lessons) >= total_lessons:
            enrollment.status = "completed"
            if enrollment.completed_at is None:
                enrollment.completed_at = datetime.now(UTC)
        else:
            enrollment.status = "in_progress"

        db.commit()
        db.refresh(enrollment)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Lesson progress could not be saved.",
        ) from None

    return {
        "course_id": course.id,
        "completed_lessons": enrollment.completed_lessons or [],
        "completed_lesson_count": len(enrollment.completed_lessons or []),
        "total_lessons": total_lessons,
        "status": enrollment.status,
        "completed_at": enrollment.completed_at,
    }

@router.post("/{course_id}/quiz")
def get_or_generate_course_quiz(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Generate or return the final quiz after all course lessons are complete."""
    course = _get_owned_course(db, course_id, current_user.id)
    content = course.course_content or {}
    total_lessons = sum(
        len(module.get("lessons", []))
        for module in content.get("modules", [])
        if isinstance(module, dict)
    )

    try:
        enrollment = _get_or_create_enrollment(db, course, current_user.id)
        completed = set(enrollment.completed_lessons or [])
        if total_lessons == 0 or len(completed) < total_lessons:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Complete all course lessons before starting the final quiz.",
            )

        if enrollment.quiz_content is None:
            enrollment.quiz_content = generate_course_quiz(content)
            db.commit()
            db.refresh(enrollment)
        else:
            db.rollback()

    except QuizServiceError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The final quiz could not be saved.",
        ) from None

    return {
        "course_id": course.id,
        "quiz": _public_quiz(enrollment.quiz_content),
        "submitted": enrollment.quiz_score is not None,
    }


@router.post("/{course_id}/quiz/submit")
def submit_course_quiz(
    course_id: UUID,
    request: SubmitQuizRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Grade submitted answers on the server and persist the result."""
    course = _get_owned_course(db, course_id, current_user.id)

    try:
        enrollment = db.scalar(
            select(CourseEnrollment).where(
                CourseEnrollment.course_id == course.id,
                CourseEnrollment.user_id == current_user.id,
            )
        )
        if enrollment is None or enrollment.quiz_content is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Generate the final quiz before submitting answers.",
            )
        if enrollment.quiz_score is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This final quiz has already been submitted.",
            )

        questions = enrollment.quiz_content.get("questions", [])
        if len(questions) != 10:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="The saved quiz is invalid. Generate a new quiz.",
            )

        correct_count = sum(
            1
            for question in questions
            if request.answers[question["question_number"]]
            == question["correct_option"]
        )
        total = len(questions)
        passed = correct_count / total >= 0.7

        enrollment.quiz_answers = {
            str(number): option
            for number, option in request.answers.items()
        }
        enrollment.quiz_score = correct_count
        enrollment.quiz_total = total
        enrollment.passed = passed

        db.commit()
        db.refresh(enrollment)

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Your quiz result could not be saved.",
        ) from None

    return {
        "course_id": course.id,
        "score": enrollment.quiz_score,
        "total": enrollment.quiz_total,
        "percentage": round((enrollment.quiz_score / enrollment.quiz_total) * 100),
        "passed": enrollment.passed,
        "pass_mark": 70,
        "message": (
            "Congratulations! You passed the final assessment."
            if enrollment.passed
            else "You did not reach the 70% pass mark."
        ),
    }
