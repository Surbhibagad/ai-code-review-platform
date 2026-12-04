"""Code submission and file upload API endpoints."""

from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from app.api.dependencies import get_analysis_service, get_submission_service
from app.core.config import Settings, get_settings
from app.core.exceptions import PayloadTooLargeError
from app.schemas.analysis import CodeAnalysisResponse, CodeAnalyzeRequest
from app.schemas.common import ErrorResponse, SupportedLanguage
from app.schemas.submission import CodeSubmissionResponse, CodeSubmitRequest
from app.services.analysis_service import AnalysisService
from app.services.submission_service import SubmissionService

router = APIRouter(prefix="/code", tags=["Code Submission"])


@router.post(
    "/submit",
    response_model=CodeSubmissionResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit source code as JSON",
    responses={
        400: {"model": ErrorResponse, "description": "Unsupported language or invalid input"},
        413: {"model": ErrorResponse, "description": "Submitted code exceeds size limit"},
        422: {"model": ErrorResponse, "description": "Schema validation error"},
    },
)
async def submit_code(
    payload: CodeSubmitRequest,
    service: SubmissionService = Depends(get_submission_service),
) -> CodeSubmissionResponse:
    """Validate source code submitted in a JSON payload."""
    return service.submit_code(payload)


@router.post(
    "/upload",
    response_model=CodeSubmissionResponse,
    status_code=status.HTTP_200_OK,
    summary="Upload a source code file",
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
    settings: Settings = Depends(get_settings),
    service: SubmissionService = Depends(get_submission_service),
) -> CodeSubmissionResponse:
    """Validate an uploaded source code file using a bounded memory read."""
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
    )


@router.post(
    "/analyze",
    response_model=CodeAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Run deterministic static and complexity analysis on source code",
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
