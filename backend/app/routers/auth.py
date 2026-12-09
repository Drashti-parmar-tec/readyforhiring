# ruff: noqa: B008
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import EducationProfile, User
from app.schemas import (
    AuthResponse,
    EducationProfileResponse,
    LoginRequest,
    RegisterRequest,
    UserProfileResponse,
    UserProfileUpdate,
)
from app.security import (
    create_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def build_auth_response(
    db: Session,
    user: User,
) -> AuthResponse:
    """Build a safe response containing account and education details."""

    education = db.scalar(
        select(EducationProfile).where(EducationProfile.user_id == user.id)
    )

    education_response = None
    if education is not None:
        education_response = EducationProfileResponse(
            education_level=education.education_level,
            qualification=education.qualification,
            stream=education.stream,
            specialization=education.specialization,
            study_year=education.study_year,
            career_goal=education.career_goal,
        )

    user_response = UserProfileResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        language=user.language,
        education=education_response,
    )

    return AuthResponse(
        access_token=create_access_token(user.id),
        token_type="bearer",
        user=user_response,
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Create an account and its education profile."""

    email = str(request.email).strip().lower()

    existing_user = db.scalar(select(User).where(User.email == email))
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        full_name=request.full_name.strip(),
        email=email,
        password_hash=hash_password(request.password),
        language="en",
    )

    try:
        db.add(user)
        db.flush()

        education = EducationProfile(
            user_id=user.id,
            education_level=request.education.education_level,
            qualification=request.education.qualification,
            stream=request.education.stream,
            specialization=request.education.specialization,
            study_year=request.education.study_year,
            career_goal=request.education.career_goal,
        )
        db.add(education)
        db.commit()

        db.refresh(user)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None

    return build_auth_response(db, user)


@router.post(
    "/login",
    response_model=AuthResponse,
)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Verify credentials and issue an access token."""

    email = str(request.email).strip().lower()

    user = db.scalar(select(User).where(User.email == email))

    if (
        user is None
        or not user.password_hash
        or not verify_password(request.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return build_auth_response(db, user)


@router.get(
    "/me",
    response_model=UserProfileResponse,
)
def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Return the profile belonging to the authenticated user."""

    education = db.scalar(
        select(EducationProfile).where(EducationProfile.user_id == current_user.id)
    )

    education_response = None
    if education is not None:
        education_response = EducationProfileResponse(
            education_level=education.education_level,
            qualification=education.qualification,
            stream=education.stream,
            specialization=education.specialization,
            study_year=education.study_year,
            career_goal=education.career_goal,
        )

    return UserProfileResponse(
        id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        language=current_user.language,
        education=education_response,
    )

@router.put(
    "/me",
    response_model=UserProfileResponse,
)
def update_my_profile(
    request: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Update the authenticated user's personal and education details."""

    update_data = request.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least one profile field to update.",
        )

    if "full_name" in update_data:
        full_name = update_data["full_name"]
        if full_name is None or not full_name.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Full name cannot be empty.",
            )
        current_user.full_name = full_name.strip()

    if "education" in update_data and update_data["education"] is not None:
        education_data = request.education.model_dump(exclude_unset=True)

        education = db.scalar(
            select(EducationProfile).where(
                EducationProfile.user_id == current_user.id
            )
        )

        if education is None:
            education = EducationProfile(user_id=current_user.id)
            db.add(education)

        for field, value in education_data.items():
            if isinstance(value, str):
                value = value.strip() or None
            setattr(education, field, value)

    try:
        db.commit()
        db.refresh(current_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The profile could not be updated because of a data conflict.",
        ) from None

    education = db.scalar(
        select(EducationProfile).where(
            EducationProfile.user_id == current_user.id
        )
    )

    education_response = None
    if education is not None:
        education_response = EducationProfileResponse(
            education_level=education.education_level,
            qualification=education.qualification,
            stream=education.stream,
            specialization=education.specialization,
            study_year=education.study_year,
            career_goal=education.career_goal,
        )

    return UserProfileResponse(
        id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        language=current_user.language,
        education=education_response,
    )
