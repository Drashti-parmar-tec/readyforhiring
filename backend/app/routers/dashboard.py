from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import CareerResult, Interview, User
from app.schemas import (
    DashboardCareerDiscovery,
    DashboardLatestFeedback,
    DashboardOverview,
    DashboardResponse,
    InterviewScoreHistoryItem,
)

router = APIRouter(
    prefix="/api/dashboard",
    tags=["Dashboard"],
)

DB_DEPENDENCY = Depends(get_db)
CURRENT_USER_DEPENDENCY = Depends(get_current_user)


def _get_json_dict(value: object) -> dict:
    """Return a dictionary for valid JSON objects, otherwise an empty one."""
    return value if isinstance(value, dict) else {}


@router.get(
    "/me",
    response_model=DashboardResponse,
    status_code=status.HTTP_200_OK,
)
def get_dashboard(
    current_user: Annotated[User, CURRENT_USER_DEPENDENCY],
    db: Annotated[Session, DB_DEPENDENCY],
) -> DashboardResponse:
    """Retrieve dashboard statistics for the authenticated user."""

    user_id = current_user.id

    total_interviews = (
        db.scalar(select(func.count(Interview.id)).where(Interview.user_id == user_id))
        or 0
    )

    completed_interviews = (
        db.scalar(
            select(func.count(Interview.id)).where(
                Interview.user_id == user_id,
                Interview.status == "completed",
            )
        )
        or 0
    )

    average_score = db.scalar(
        select(func.avg(Interview.overall_score)).where(
            Interview.user_id == user_id,
            Interview.status == "completed",
            Interview.overall_score.is_not(None),
        )
    )

    interviews = db.scalars(
        select(Interview)
        .where(
            Interview.user_id == user_id,
            Interview.status == "completed",
            Interview.overall_score.is_not(None),
        )
        .order_by(Interview.created_at.desc())
        .limit(20)
    ).all()

    score_history = [
        InterviewScoreHistoryItem(
            interview_id=interview.id,
            role=interview.role,
            overall_score=interview.overall_score,
            created_at=interview.created_at,
        )
        for interview in interviews
    ]

    latest_feedback = None

    if interviews:
        latest_interview = interviews[0]
        report = _get_json_dict(latest_interview.report_json)

        latest_feedback = DashboardLatestFeedback(
            interview_id=latest_interview.id,
            role=latest_interview.role,
            overall_score=latest_interview.overall_score,
            strengths=(
                report.get("strengths")
                if isinstance(report.get("strengths"), list)
                else []
            ),
            improvements=(
                report.get("improvements")
                if isinstance(report.get("improvements"), list)
                else []
            ),
            summary=(
                report.get("summary") if isinstance(report.get("summary"), str) else ""
            ),
            created_at=latest_interview.created_at,
        )

    latest_career_result = db.scalars(
        select(CareerResult)
        .where(CareerResult.user_id == user_id)
        .order_by(CareerResult.created_at.desc())
        .limit(1)
    ).first()

    latest_career_discovery = None

    if latest_career_result is not None:
        career_data = _get_json_dict(latest_career_result.result_json)
        recommendations = career_data.get("recommendations")

        latest_career_discovery = DashboardCareerDiscovery(
            career_result_id=latest_career_result.id,
            recommendations=(
                recommendations if isinstance(recommendations, list) else []
            ),
            created_at=latest_career_result.created_at,
        )

    return DashboardResponse(
        user_id=user_id,
        overview=DashboardOverview(
            total_interviews=total_interviews,
            completed_interviews=completed_interviews,
            average_score=(
                round(float(average_score), 1) if average_score is not None else None
            ),
        ),
        score_history=score_history,
        latest_feedback=latest_feedback,
        latest_career_discovery=latest_career_discovery,
    )
