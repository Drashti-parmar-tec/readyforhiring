import logging
from io import BytesIO
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import Interview, InterviewTurn, User
from app.schemas import (
    InterviewAnswerRequest,
    InterviewAnswerResponse,
    InterviewFeedbackRequest,
    InterviewFeedbackResponse,
    InterviewRoundConfirmRequest,
    InterviewStartResponse,
)
from app.services.feedback_service import (
    FeedbackServiceError,
    generate_interview_feedback,
)
from app.services.interview_service import (
    InterviewServiceError,
    generate_interview_question,
    generate_round_question_count,
)
from app.services.rate_limit_service import (
    RateLimitExceeded,
    check_rate_limit,
)
from app.services.transcription_service import (
    TranscriptionServiceError,
    transcribe_audio_with_timestamps,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/interview",
    tags=["AI Interview"],
)

DB_DEPENDENCY = Depends(get_db)
CURRENT_USER_DEPENDENCY = Depends(get_current_user)

MAX_AUDIO_SIZE = 10 * 1024 * 1024
MAX_RESUME_SIZE = 5 * 1024 * 1024
MAX_RESUME_PAGES = 20
MIN_ROUND_QUESTIONS = 3
MAX_ROUND_QUESTIONS = 8


def _enforce_interview_rate_limit(
    user_id: Any,
    endpoint: str,
    limit: int,
) -> None:
    """Apply a per-user limit and translate rejections into HTTP 429."""
    try:
        check_rate_limit(user_id=user_id, endpoint=endpoint, limit=limit)
    except RateLimitExceeded as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please try again later.",
            headers={"Retry-After": "3600"},
        ) from exc


def _extract_resume_text(file_data: bytes) -> str:
    """Validate a PDF resume and extract readable text."""

    try:
        reader = PdfReader(BytesIO(file_data), strict=True)

        if reader.is_encrypted:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password-protected PDFs are not supported.",
            )

        if len(reader.pages) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The PDF contains no pages.",
            )

        if len(reader.pages) > MAX_RESUME_PAGES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Resume cannot exceed {MAX_RESUME_PAGES} pages.",
            )

        resume_text = "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

    except HTTPException:
        raise
    except (PdfReadError, ValueError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not read the PDF. Please upload a valid PDF.",
        ) from exc

    if not resume_text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No readable text was found. Scanned PDFs are not supported yet.",
        )

    return resume_text.strip()


def _ordered_interview_turns(
    interview: Interview,
    db: Session,
) -> list[InterviewTurn]:
    """Load all turns in their original global order."""

    return db.scalars(
        select(InterviewTurn)
        .where(InterviewTurn.interview_id == interview.id)
        .order_by(InterviewTurn.turn_number)
    ).all()


def _turns_with_round_numbers(
    turns: list[InterviewTurn],
    question_counts: dict,
) -> list[dict[str, str | int]]:
    """Derive each turn's round from the saved per-round question counts."""

    normalized_counts: dict[int, int] = {}

    for key, value in (question_counts or {}).items():
        try:
            round_number = int(key)
        except (TypeError, ValueError) as exc:
            raise ValueError("Saved interview round data is invalid.") from exc

        if (
            round_number not in (1, 2, 3)
            or isinstance(value, bool)
            or not isinstance(value, int)
            or not MIN_ROUND_QUESTIONS <= value <= MAX_ROUND_QUESTIONS
        ):
            raise ValueError("Saved interview round data is invalid.")

        normalized_counts[round_number] = value

    result: list[dict[str, str | int]] = []
    cumulative_end = 0
    round_ranges: list[tuple[int, int, int]] = []

    for round_number in (1, 2, 3):
        count = normalized_counts.get(round_number)
        if count is None:
            continue
        round_ranges.append((cumulative_end + 1, cumulative_end + count, round_number))
        cumulative_end += count

    for turn in turns:
        assigned_round = next(
            (
                round_number
                for start_number, end_number, round_number in round_ranges
                if start_number <= turn.turn_number <= end_number
            ),
            None,
        )

        if assigned_round is None:
            raise ValueError("Could not determine the interview round for a turn.")

        result.append(
            {
                "question": turn.question,
                "answer": turn.answer or "",
                "round_number": assigned_round,
            }
        )

    return result


def _current_round_turns(
    turns: list[InterviewTurn],
    question_counts: dict,
    current_round: int,
) -> list[InterviewTurn]:
    """Return turns belonging to the current round."""

    previous_question_total = sum(
        int(question_counts.get(str(round_number), 0))
        for round_number in range(1, current_round)
    )
    current_question_total = question_counts.get(str(current_round))

    if not isinstance(current_question_total, int):
        raise TypeError("The current round question count is missing.")

    return [
        turn
        for turn in turns
        if previous_question_total
        < turn.turn_number
        <= previous_question_total + current_question_total
    ]


@router.post(
    "/start",
    response_model=InterviewStartResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_interview(
    resume: Annotated[UploadFile, File()],
    current_user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> InterviewStartResponse:
    """Start a resume-based interview for the authenticated user."""

    try:
        _enforce_interview_rate_limit(current_user.id, "interview.start", 5)
        filename = (resume.filename or "").lower().strip()

        if not filename.endswith(".pdf") or resume.content_type != "application/pdf":
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Please upload a PDF resume.",
            )

        file_data = await resume.read(MAX_RESUME_SIZE + 1)

        if not file_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded resume is empty.",
            )

        if len(file_data) > MAX_RESUME_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Resume file must be 5 MB or smaller.",
            )

        if not file_data.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file is not a valid PDF.",
            )

        resume_text = _extract_resume_text(file_data)

        # Round 1 is planned before the interview is saved or its first
        # question is generated. Future round counts are not requested.
        total_questions = generate_round_question_count(
            resume_text=resume_text,
            round_number=1,
            previous_turns=[],
        )

        interview = Interview(
            user_id=current_user.id,
            role="Resume-based interview",
            resume_text=resume_text,
            current_round=1,
            round_question_counts={"1": total_questions},
            status="in_progress",
        )
        db.add(interview)
        db.flush()

        question = generate_interview_question(
            resume_text=resume_text,
            round_number=1,
            question_number=1,
            total_questions=total_questions,
            previous_turns=[],
        )

        db.add(
            InterviewTurn(
                interview_id=interview.id,
                turn_number=1,
                question=question.question,
            )
        )
        db.commit()

        return InterviewStartResponse(
            interview_id=interview.id,
            round_number=1,
            total_questions=total_questions,
            question=question,
        )

    except HTTPException:
        db.rollback()
        raise
    except InterviewServiceError as exc:
        logger.exception("Interview service failed while starting an interview")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The interview service is temporarily unavailable. Please try again.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error while starting an interview")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not start the interview. Please try again.",
        ) from exc
    finally:
        await resume.close()


@router.post(
    "/answer",
    response_model=InterviewAnswerResponse,
    status_code=status.HTTP_200_OK,
)
def submit_interview_answer(
    request: InterviewAnswerRequest,
    current_user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> InterviewAnswerResponse:
    """Save an answer and continue or complete the current interview round."""

    try:
        interview = db.get(Interview, request.interview_id)

        if interview is None or interview.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview not found.",
            )

        if interview.status != "in_progress":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This interview is not accepting answers right now.",
            )

        turns = _ordered_interview_turns(interview, db)

        if not turns:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Interview has no questions.",
            )

        latest_turn = turns[-1]

        if latest_turn.answer is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This question has already been answered.",
            )

        question_counts = interview.round_question_counts or {}
        current_round = interview.current_round
        current_round_turns = _current_round_turns(
            turns,
            question_counts,
            current_round,
        )

        if not current_round_turns or current_round_turns[-1].id != latest_turn.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The current interview round is in an invalid state.",
            )

        latest_turn.answer = request.answer.strip()
        current_question_number = len(current_round_turns)
        total_questions = question_counts.get(str(current_round))

        if not isinstance(total_questions, int):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The current round question count is missing.",
            )

        # Count only valid answer submissions, after ownership and interview
        # state checks, but before changing data or making an AI request.
        _enforce_interview_rate_limit(
            current_user.id,
            "interview.answer",
            30,
        )

        if current_question_number >= total_questions:
            if current_round < 3:
                interview.status = "awaiting_round_confirmation"
                db.commit()

                return InterviewAnswerResponse(
                    interview_id=interview.id,
                    round_completed=True,
                    waiting_for_confirmation=True,
                    completed_round=current_round,
                    next_round=current_round + 1,
                    round_congratulation=(
                        f"Congratulations! You've completed Round {current_round}. "
                        f"Would you like to continue to Round {current_round + 1}?"
                    ),
                )

            interview.status = "awaiting_feedback"
            db.commit()

            return InterviewAnswerResponse(
                interview_id=interview.id,
                is_completed=True,
                round_completed=True,
                waiting_for_confirmation=False,
                completed_round=3,
                next_round=None,
                round_congratulation=(
                    "Congratulations! You've completed all three interview rounds. "
                    "Your final feedback is ready to be generated."
                ),
            )

        previous_turns = _turns_with_round_numbers(
            turns,
            question_counts,
        )
        next_question_number = current_question_number + 1
        next_global_turn_number = len(turns) + 1

        question = generate_interview_question(
            resume_text=interview.resume_text or "",
            round_number=current_round,
            question_number=next_question_number,
            total_questions=total_questions,
            previous_turns=previous_turns,
        )

        db.add(
            InterviewTurn(
                interview_id=interview.id,
                turn_number=next_global_turn_number,
                question=question.question,
            )
        )
        db.commit()

        return InterviewAnswerResponse(
            interview_id=interview.id,
            next_question=question,
            is_completed=False,
            round_completed=False,
            waiting_for_confirmation=False,
        )

    except HTTPException:
        db.rollback()
        raise
    except InterviewServiceError as exc:
        logger.exception("Interview service failed while submitting an answer")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The interview service is temporarily unavailable. Please try again.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error while submitting an interview answer")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not submit your answer. Please try again.",
        ) from exc


@router.post(
    "/confirm-round",
    response_model=InterviewStartResponse,
    status_code=status.HTTP_200_OK,
)
def confirm_next_interview_round(
    request: InterviewRoundConfirmRequest,
    current_user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> InterviewStartResponse:
    """Start the next round only after the candidate explicitly confirms."""

    try:
        _enforce_interview_rate_limit(current_user.id, "interview.confirm_round", 5)
        interview = db.get(Interview, request.interview_id)

        if interview is None or interview.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview not found.",
            )

        if interview.status != "awaiting_round_confirmation":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This interview is not waiting for round confirmation.",
            )

        expected_round = interview.current_round + 1

        if request.next_round != expected_round or expected_round not in (2, 3):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The requested next round is invalid.",
            )

        turns = _ordered_interview_turns(interview, db)
        previous_turns = _turns_with_round_numbers(
            turns,
            interview.round_question_counts or {},
        )

        total_questions = generate_round_question_count(
            resume_text=interview.resume_text or "",
            round_number=expected_round,
            previous_turns=previous_turns,
        )

        # Save the new round and its AI-selected count before generating
        # the first question. The count stays fixed for this round.
        updated_counts = dict(interview.round_question_counts or {})
        updated_counts[str(expected_round)] = total_questions
        interview.round_question_counts = updated_counts
        interview.current_round = expected_round

        question = generate_interview_question(
            resume_text=interview.resume_text or "",
            round_number=expected_round,
            question_number=1,
            total_questions=total_questions,
            previous_turns=previous_turns,
        )

        db.add(
            InterviewTurn(
                interview_id=interview.id,
                turn_number=len(turns) + 1,
                question=question.question,
            )
        )
        interview.status = "in_progress"
        db.commit()

        return InterviewStartResponse(
            interview_id=interview.id,
            round_number=expected_round,
            total_questions=total_questions,
            question=question,
        )

    except HTTPException:
        db.rollback()
        raise
    except InterviewServiceError as exc:
        logger.exception("Interview service failed while confirming the next round")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The interview service is temporarily unavailable. Please try again.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error while starting the next interview round")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not start the next interview round. Please try again.",
        ) from exc


@router.post(
    "/feedback",
    response_model=InterviewFeedbackResponse,
    status_code=status.HTTP_200_OK,
)
def get_interview_feedback(
    request: InterviewFeedbackRequest,
    current_user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> InterviewFeedbackResponse:
    """Generate and save feedback after all three rounds are complete."""

    try:
        _enforce_interview_rate_limit(current_user.id, "interview.feedback", 3)
        interview = db.get(Interview, request.interview_id)

        if interview is None or interview.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview not found.",
            )

        if interview.status not in ("awaiting_feedback", "completed"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Complete all three interview rounds first.",
            )

        if interview.status == "completed" and interview.report_json:
            return InterviewFeedbackResponse.model_validate(
                {
                    **interview.report_json,
                    "interview_id": interview.id,
                }
            )

        turns = _ordered_interview_turns(interview, db)
        question_counts = interview.round_question_counts or {}

        if set(question_counts.keys()) != {"1", "2", "3"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="All three interview rounds must be completed first.",
            )

        expected_total = sum(question_counts.values())

        if len(turns) != expected_total or any(
            not turn.answer or not turn.answer.strip() for turn in turns
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="All interview questions must be answered before feedback.",
            )

        interview_data = _turns_with_round_numbers(
            turns,
            question_counts,
        )

        feedback = generate_interview_feedback(
            interview_id=interview.id,
            resume_text=interview.resume_text or "",
            interview_turns=interview_data,
        )

        interview.overall_score = feedback.overall_score
        interview.report_json = feedback.model_dump(
            mode="json",
            exclude={"interview_id"},
        )
        interview.status = "completed"
        db.commit()

        return feedback

    except HTTPException:
        db.rollback()
        raise
    except (FeedbackServiceError, ValueError) as exc:
        logger.exception("Feedback generation or validation failed")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Interview feedback is temporarily unavailable. Please try again.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error while generating interview feedback")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not generate interview feedback. Please try again.",
        ) from exc


@router.post(
    "/transcribe",
    status_code=status.HTTP_200_OK,
)
async def transcribe_interview_audio(
    audio: Annotated[UploadFile, File()],
    current_user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> dict[str, Any]:
    """Transcribe audio for an authenticated user using Groq Whisper."""

    _enforce_interview_rate_limit(current_user.id, "interview.transcribe", 30)

    if not audio.content_type or not audio.content_type.startswith("audio/"):
        await audio.close()
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Please upload a valid audio recording.",
        )

    try:
        audio_data = await audio.read(MAX_AUDIO_SIZE + 1)

        if not audio_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded audio file is empty.",
            )

        if len(audio_data) > MAX_AUDIO_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Audio file must be 10 MB or smaller.",
            )

        filename = audio.filename or "recording.webm"
        transcription = transcribe_audio_with_timestamps(
            audio_data=audio_data,
            filename=filename,
        )

        return {
            "text": transcription["text"],
            "duration": transcription["duration"],
            "words": transcription["words"],
        }

    except HTTPException:
        raise
    except TranscriptionServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Audio transcription is temporarily unavailable. Please try again.",
        ) from exc
    finally:
        await audio.close()
