from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, model_validator

# -----------------------------------------
# Authentication and User Profile schemas
# -----------------------------------------


class EducationProfileCreate(BaseModel):
    """Validate education details during registration."""

    education_level: str = Field(min_length=2, max_length=100)
    qualification: str = Field(min_length=2, max_length=150)
    stream: str = Field(min_length=2, max_length=150)
    specialization: str | None = Field(default=None, max_length=150)
    study_year: str | None = Field(default=None, max_length=50)
    career_goal: str | None = Field(default=None, max_length=200)


class RegisterRequest(BaseModel):
    """Validate a new account registration."""

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    education: EducationProfileCreate


class LoginRequest(BaseModel):
    """Validate an account login request."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EducationProfileResponse(BaseModel):
    """Return the user's education information."""

    education_level: str | None = None
    qualification: str | None = None
    stream: str | None = None
    specialization: str | None = None
    study_year: str | None = None
    career_goal: str | None = None


class UserProfileResponse(BaseModel):
    """Return authenticated user account information."""

    id: UUID
    full_name: str
    email: EmailStr
    language: str
    education: EducationProfileResponse | None = None



class EducationProfileUpdate(BaseModel):
    """Validate editable education details on a student's profile."""

    education_level: str | None = Field(default=None, min_length=2, max_length=100)
    qualification: str | None = Field(default=None, min_length=2, max_length=150)
    stream: str | None = Field(default=None, min_length=2, max_length=150)
    specialization: str | None = Field(default=None, max_length=150)
    study_year: str | None = Field(default=None, max_length=50)
    career_goal: str | None = Field(default=None, max_length=200)


class UserProfileUpdate(BaseModel):
    """Validate editable account and education profile fields."""

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    education: EducationProfileUpdate | None = None


class AuthResponse(BaseModel):
    """Return an access token and authenticated user profile."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserProfileResponse


# -----------------------------------------
# Career Discovery schemas
# -----------------------------------------


class CareerDiscoverRequest(BaseModel):
    """Validate the user's career discovery input."""

    interests: list[str] = Field(default_factory=list, max_length=20)
    skills: list[str] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def validate_profile(self):
        if not self.interests and not self.skills:
            raise ValueError("Provide at least one interest or skill.")

        return self


class CareerRecommendation(BaseModel):
    """Validate one AI-generated career recommendation."""

    career_id: str = Field(min_length=1)
    match_score: int = Field(ge=0, le=100)
    reason: str = Field(min_length=1)
    matching_skills: list[str]
    skill_gaps: list[str]
    next_steps: list[str] = Field(min_length=1)


class CareerDiscoverResponse(BaseModel):
    """Validate the complete career discovery result."""

    recommendations: list[CareerRecommendation] = Field(max_length=5)


# -----------------------------------------
# AI Interview schemas
# -----------------------------------------


class InterviewStartRequest(BaseModel):
    """Legacy role-based request retained during the API transition."""

    role: str = Field(min_length=2, max_length=100)


class InterviewAnswerRequest(BaseModel):
    """Validate a candidate's answer during an interview."""

    interview_id: UUID
    answer: str = Field(min_length=1, max_length=5000)


class InterviewRoundConfirmRequest(BaseModel):
    """Validate a candidate's explicit confirmation to continue."""

    interview_id: UUID
    next_round: int = Field(ge=2, le=3)


class InterviewQuestionResponse(BaseModel):
    """Validate one AI-generated interview question."""

    question: str = Field(min_length=1, max_length=2000)
    question_type: str = Field(pattern="^(technical|behavioral|situational)$")
    question_number: int = Field(ge=1, le=20)
    total_questions: int = Field(ge=1, le=20)
    round_number: int = Field(default=1, ge=1, le=3)


class InterviewStartResponse(BaseModel):
    """Return the interview ID, current round plan, and first question."""

    interview_id: UUID
    round_number: int = Field(default=1, ge=1, le=3)
    total_questions: int = Field(ge=1, le=20)
    question: InterviewQuestionResponse


class InterviewRoundReview(BaseModel):
    """Return the AI's individual assessment of one completed round."""

    round_number: int = Field(ge=1, le=3)
    score: int = Field(ge=0, le=100)
    eligible_for_next_round: bool | None = None
    overview: str = Field(min_length=1, max_length=2000)
    strengths: list[str] = Field(min_length=1, max_length=10)
    weaknesses: list[str] = Field(min_length=1, max_length=10)
    improvements: list[str] = Field(min_length=1, max_length=10)
    interviewer_message: str = Field(min_length=1, max_length=2000)


class InterviewAnswerResponse(BaseModel):
    """Return next question or indicate that the current round has ended."""

    interview_id: UUID
    next_question: InterviewQuestionResponse | None = None
    is_completed: bool = False
    round_completed: bool = False
    waiting_for_confirmation: bool = False
    completed_round: int | None = Field(default=None, ge=1, le=3)
    next_round: int | None = Field(default=None, ge=2, le=3)
    round_congratulation: str | None = Field(default=None, max_length=1000)
    round_review: InterviewRoundReview | None = None

class InterviewFeedbackRequest(BaseModel):
    """Validate a request to generate interview feedback."""

    interview_id: UUID


class InterviewRoundFeedback(BaseModel):
    """Summarize candidate performance in one interview round."""

    round_number: int = Field(ge=1, le=3)
    score: int = Field(ge=0, le=100)
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    summary: str = Field(min_length=1, max_length=1500)


class InterviewFeedbackResponse(BaseModel):
    """Validate final feedback across all three interview rounds."""

    interview_id: UUID
    overall_score: int = Field(ge=0, le=100)
    strengths: list[str]
    improvements: list[str]
    summary: str = Field(min_length=1, max_length=3000)
    round_feedback: list[InterviewRoundFeedback] = Field(
        default_factory=list,
        max_length=3,
    )


# -----------------------------------------
# Dashboard schemas
# -----------------------------------------


class DashboardOverview(BaseModel):
    """Return the user's interview statistics."""

    total_interviews: int = Field(ge=0)
    completed_interviews: int = Field(ge=0)
    average_score: float | None = Field(default=None, ge=0, le=100)


class InterviewScoreHistoryItem(BaseModel):
    """Return one completed interview's score history."""

    interview_id: UUID
    role: str
    overall_score: int = Field(ge=0, le=100)
    created_at: datetime


class DashboardLatestFeedback(BaseModel):
    """Return the user's latest interview feedback."""

    interview_id: UUID
    role: str
    overall_score: int = Field(ge=0, le=100)
    strengths: list[str]
    improvements: list[str]
    summary: str
    created_at: datetime


class DashboardCareerDiscovery(BaseModel):
    """Return the user's latest career discovery result."""

    career_result_id: UUID
    recommendations: list[CareerRecommendation]
    created_at: datetime


class DashboardResponse(BaseModel):
    """Return all dashboard information for one user."""

    user_id: UUID
    overview: DashboardOverview
    score_history: list[InterviewScoreHistoryItem]
    latest_feedback: DashboardLatestFeedback | None = None
    latest_career_discovery: DashboardCareerDiscovery | None = None


# -----------------------------------------
# Resume Analysis schemas
# -----------------------------------------


class ResumeAnalysisResponse(BaseModel):
    """Validate the AI-generated resume analysis."""

    overall_score: int = Field(ge=0, le=100)
    target_role: str = Field(min_length=2, max_length=150)
    summary: str = Field(min_length=1, max_length=3000)
    strengths: list[str] = Field(max_length=15)
    improvements: list[str] = Field(max_length=15)
    skills_found: list[str] = Field(max_length=30)
    missing_skills: list[str] = Field(max_length=30)
    ats_feedback: list[str] = Field(max_length=15)
    recommended_actions: list[str] = Field(min_length=1, max_length=15)


# -----------------------------------------
# AI Career Assistant schemas
# -----------------------------------------


class ChatMessageRequest(BaseModel):
    """Validate a message sent to the AI career assistant."""

    message: str = Field(min_length=1, max_length=4000)


class ChatMessageResponse(BaseModel):
    """Return the user's message and the assistant's response."""

    user_message: str
    assistant_message: str


class ChatHistoryMessage(BaseModel):
    """Return one saved message from the conversation."""

    id: UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime


class ChatHistoryResponse(BaseModel):
    """Return the user's saved conversation history."""

    messages: list[ChatHistoryMessage]


# -----------------------------------------
# Career Roadmap schemas
# -----------------------------------------


class CareerRoadmapRequest(BaseModel):
    """Validate a career search request for the AI roadmap generator."""

    career_query: str = Field(min_length=2, max_length=150)
    country: str | None = Field(default=None, min_length=2, max_length=100)


class CareerRoadmapNode(BaseModel):
    """Represent one topic in the branching career roadmap."""

    id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1, max_length=1000)
    category: Literal[
        "education",
        "skill",
        "course",
        "exam",
        "project",
        "experience",
        "specialization",
        "career_step",
    ]
    level: Literal["beginner", "intermediate", "advanced", "expert"]
    children: list["CareerRoadmapNode"] = Field(default_factory=list, max_length=12)


class CareerRoadmapResponse(BaseModel):
    """Validate the complete AI-generated career roadmap tree."""

    career_title: str = Field(min_length=2, max_length=150)
    country: str | None = Field(default=None, max_length=100)
    overview: str = Field(min_length=1, max_length=2000)
    estimated_duration: str | None = Field(default=None, max_length=150)
    important_notes: list[str] = Field(default_factory=list, max_length=12)
    roadmap: list[CareerRoadmapNode] = Field(min_length=1, max_length=12)
