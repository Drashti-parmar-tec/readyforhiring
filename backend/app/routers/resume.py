from io import BytesIO
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import EducationProfile, ResumeReport, User
from app.schemas import ResumeAnalysisResponse
from app.services.resume_service import (
    ResumeServiceError,
    analyze_resume,
)

router = APIRouter(
    prefix="/api/resume",
    tags=["Resume Analysis"],
)

DB_DEPENDENCY = Depends(get_db)
CURRENT_USER_DEPENDENCY = Depends(get_current_user)

MAX_RESUME_SIZE = 5 * 1024 * 1024
MAX_RESUME_PAGES = 20


@router.post(
    "/analyze",
    response_model=ResumeAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
)
async def analyze_uploaded_resume(
    resume: Annotated[UploadFile, File()],
    target_role: Annotated[str, Form(min_length=2, max_length=150)],
    current_user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> ResumeAnalysisResponse:
    """Upload and analyze a PDF resume for the authenticated user."""

    try:
        filename = (resume.filename or "").lower().strip()

        if not filename.endswith(".pdf"):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Only PDF resume files are supported.",
            )

        if resume.content_type != "application/pdf":
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Please upload a valid PDF file.",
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

            resume_text = "\n".join(page.extract_text() or "" for page in reader.pages)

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
                detail=(
                    "No readable text was found. Scanned PDFs are not supported yet."
                ),
            )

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

        analysis = analyze_resume(
            resume_text=resume_text,
            target_role=target_role.strip(),
            education_profile=education_profile,
        )

        report = ResumeReport(
            user_id=current_user.id,
            target_role=analysis.target_role,
            report_json=analysis.model_dump(mode="json"),
        )

        db.add(report)
        db.commit()

        return analysis

    except HTTPException:
        db.rollback()
        raise

    except ResumeServiceError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Resume analysis failed. Please try again.",
        ) from exc

    finally:
        await resume.close()
