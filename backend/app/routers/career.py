import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import (
    CareerResult,
    CareerRoadmapProgress,
    EducationProfile,
    User,
)
from app.schemas import (
    CareerDiscoverRequest,
    CareerDiscoverResponse,
    CareerRoadmapRequest,
    CareerRoadmapResponse,
)
from app.services.career_service import (
    CareerServiceError,
    discover_careers,
    generate_career_roadmap,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/career",
    tags=["Career Discovery"],
)

DB_DEPENDENCY = Depends(get_db)
CURRENT_USER_DEPENDENCY = Depends(get_current_user)


class CareerRoadmapProgressUpdate(BaseModel):
    """Complete list of topic IDs currently marked as completed."""

    completed_topics: list[str] = Field(max_length=100)

    @field_validator("completed_topics")
    @classmethod
    def validate_topic_ids(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for value in values:
            topic_id = value.strip()
            if not topic_id or len(topic_id) > 250:
                raise ValueError("Each completed topic ID must contain 1–250 characters.")
            cleaned.append(topic_id)

        if len(cleaned) != len(set(cleaned)):
            raise ValueError("Completed topic IDs must be unique.")

        return cleaned


@router.post(
    "/discover",
    response_model=CareerDiscoverResponse,
    status_code=status.HTTP_200_OK,
)
def career_discovery(
    request: CareerDiscoverRequest,
    current_user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> CareerDiscoverResponse:
    """Generate personalized recommendations for the authenticated user."""

    try:
        education = (
            db.query(EducationProfile)
            .filter(EducationProfile.user_id == current_user.id)
            .first()
        )

        education_profile = None

        if education:
            education_profile = {
                "education_level": education.education_level,
                "qualification": education.qualification,
                "stream": education.stream,
                "specialization": education.specialization,
                "study_year": education.study_year,
                "career_goal": education.career_goal,
            }

        recommendations = discover_careers(
            interests=request.interests,
            skills=request.skills,
            education_profile=education_profile,
        )

        career_result = CareerResult(
            user_id=current_user.id,
            input_json={
                "interests": request.interests,
                "skills": request.skills,
                "education_profile": education_profile,
            },
            result_json=recommendations.model_dump(mode="json"),
        )

        db.add(career_result)
        db.commit()

        return recommendations

    except CareerServiceError as exc:
        db.rollback()
        logger.error("Career service error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Career discovery failed")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Career discovery failed. Please try again.",
        ) from exc


@router.post(
    "/roadmap/generate",
    response_model=CareerRoadmapResponse,
    status_code=status.HTTP_200_OK,
)
def create_career_roadmap(
    request: CareerRoadmapRequest,
    current_user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> CareerRoadmapResponse:
    """Generate a career-specific roadmap for the authenticated user."""

    try:
        return generate_career_roadmap(
            career_query=request.career_query,
            country=request.country,
        )
    except CareerServiceError as exc:
        logger.error("Career roadmap service error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("Career roadmap generation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not generate the career roadmap. Please try again.",
        ) from exc


@router.get(
    "/roadmap/{career_id}/progress",
    status_code=status.HTTP_200_OK,
)
def get_career_roadmap_progress(
    career_id: str,
    current_user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> dict:
    """Return the authenticated user's saved progress for one career."""

    if not career_id.strip() or len(career_id) > 150:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid career ID.",
        )

    progress = (
        db.query(CareerRoadmapProgress)
        .filter(
            CareerRoadmapProgress.user_id == current_user.id,
            CareerRoadmapProgress.career_id == career_id,
        )
        .first()
    )

    return {
        "career_id": career_id,
        "completed_topics": progress.completed_topics if progress else [],
        "updated_at": progress.updated_at if progress else None,
    }


@router.put(
    "/roadmap/{career_id}/progress",
    status_code=status.HTTP_200_OK,
)
def save_career_roadmap_progress(
    career_id: str,
    request: CareerRoadmapProgressUpdate,
    current_user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> dict:
    """Replace the saved completed-topic list for the authenticated user."""

    if not career_id.strip() or len(career_id) > 150:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid career ID.",
        )

    try:
        progress = (
            db.query(CareerRoadmapProgress)
            .filter(
                CareerRoadmapProgress.user_id == current_user.id,
                CareerRoadmapProgress.career_id == career_id,
            )
            .first()
        )

        if progress is None:
            progress = CareerRoadmapProgress(
                user_id=current_user.id,
                career_id=career_id,
                completed_topics=request.completed_topics,
            )
            db.add(progress)
        else:
            progress.completed_topics = request.completed_topics

        db.commit()
        db.refresh(progress)

        return {
            "career_id": progress.career_id,
            "completed_topics": progress.completed_topics,
            "updated_at": progress.updated_at,
        }

    except Exception:
        db.rollback()
        logger.exception("Could not save career roadmap progress")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not save roadmap progress. Please try again.",
        )
