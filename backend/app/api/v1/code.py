"""Code submission, static analysis, and persisted code review endpoints."""

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_analysis_service,
    get_current_user,
    get_review_service,
    get_submission_service,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import PayloadTooLargeError
from app.database.session import get_db
from app.models.user import User
from app.schemas.analysis import CodeAnalysisResponse, CodeAnalyzeRequest
from app.schemas.common import ErrorResponse, SupportedLanguage
from app.schemas.review import CodeReviewRequest, ReviewDetailResponse
from app.schemas.submission import CodeSubmissionResponse, CodeSubmitRequest
from app.services.analysis_service import AnalysisService
from app.services.review_service import ReviewService
from app.services.submission_service import SubmissionService

router = APIRouter(prefix="/code", tags=["Code Submission & Review"])


@router.post(
    "/submit",
    response_model=CodeSubmissionResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit and persist source code as JSON",
    responses={
        400: {"model": ErrorResponse, "description": "Unsupported language or invalid input"},
        413: {"model": ErrorResponse, "description": "Submitted code exceeds size limit"},
        422: {"model": ErrorResponse, "description": "Schema validation error"},
    },
)
async def submit_code(
    payload: CodeSubmitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: SubmissionService = Depends(get_submission_service),
) -> CodeSubmissionResponse:
    """Validate and save source code submitted in a JSON payload."""
    return service.submit_code(payload, db=db, user=current_user)


@router.post(
    "/upload",
    response_model=CodeSubmissionResponse,
    status_code=status.HTTP_200_OK,
    summary="Upload and persist a source code file",
    responses={
        400: {"model": ErrorResponse, "description": "Invalid file, extension, or language"},
        413: {"model": ErrorResponse, "description": "Uploaded file exceeds size limit"},
        422: {"model": ErrorResponse, "description": "Form validation error"},
    },
)
async def upload_code_file(
    file: UploadFile = File(..., description="UTF-8 source file to validate"),
    language: SupportedLanguage = Form(default=SupportedLanguage.PYTHON),
    project_name: str | None = Form(default=None, max_length=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    service: SubmissionService = Depends(get_submission_service),
) -> CodeSubmissionResponse:
    """Validate and save an uploaded source file using a bounded memory read."""
    limit = settings.max_upload_size_bytes
    raw_bytes = await file.read(limit + 1)
    await file.close()

    if len(raw_bytes) > limit:
        raise PayloadTooLargeError(
            f"Uploaded file exceeds maximum allowed {limit} bytes.",
            max_bytes=limit,
        )

    return service.submit_uploaded_file(
        raw_bytes=raw_bytes,
        original_filename=file.filename,
        language=language,
        project_name=project_name,
        db=db,
        user=current_user,
    )


@router.post(
    "/analyze",
    response_model=CodeAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Run stateless deterministic static and complexity analysis",
    responses={
        400: {"model": ErrorResponse, "description": "Unsupported language or invalid filename"},
        413: {"model": ErrorResponse, "description": "Source code exceeds size limit"},
        422: {"model": ErrorResponse, "description": "Schema validation error"},
    },
)
async def analyze_code(
    payload: CodeAnalyzeRequest,
    service: AnalysisService = Depends(get_analysis_service),
) -> CodeAnalysisResponse:
    """Run AST, complexity, Ruff, and Semgrep (when available) analysis."""
    return service.analyze_code(payload)


@router.post(
    "/review",
    response_model=ReviewDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Analyze code, run optional AI review, and persist review history",
    responses={
        400: {"model": ErrorResponse, "description": "Unsupported language or invalid filename"},
        413: {"model": ErrorResponse, "description": "Source code exceeds size limit"},
        422: {"model": ErrorResponse, "description": "Schema validation error"},
    },
)
async def create_code_review(
    payload: CodeReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    review_service: ReviewService = Depends(get_review_service),
) -> ReviewDetailResponse:
    """Run static analysis (and optional AI review in Phase 4) and save results."""
    return review_service.create_and_persist_review(db, current_user, payload)
