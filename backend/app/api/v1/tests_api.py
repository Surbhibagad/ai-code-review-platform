"""Automated unit test generation and isolated validation endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_user,
    get_test_generator_service,
    get_test_validation_service,
)
from app.database.session import get_db
from app.models.user import User
from app.schemas.common import ErrorResponse
from app.schemas.testing import (
    TestGenerateRequest,
    TestGenerateResponse,
    TestValidateRequest,
    TestValidateResponse,
)
from app.services.test_generator_service import TestGeneratorService
from app.services.test_validation_service import TestValidationService

router = APIRouter(prefix="/tests", tags=["Test Generation & Validation"])


@router.post(
    "/generate",
    response_model=TestGenerateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate Pytest unit test suggestions and draft code",
    responses={
        400: {"model": ErrorResponse, "description": "Syntax error or unsupported language"},
        404: {"model": ErrorResponse, "description": "Referenced submission not found"},
        413: {"model": ErrorResponse, "description": "Source code exceeds size limit"},
    },
)
async def generate_tests(
    payload: TestGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TestGeneratorService = Depends(get_test_generator_service),
) -> TestGenerateResponse:
    """Generate categorized normal/boundary/invalid Pytest cases before execution."""
    return service.generate_tests(db, current_user, payload)


@router.post(
    "/validate",
    response_model=TestValidateResponse,
    status_code=status.HTTP_200_OK,
    summary="Validate generated Pytest syntax, structure, and run in Docker sandbox when available",
    responses={
        400: {"model": ErrorResponse, "description": "Unsupported language"},
        404: {"model": ErrorResponse, "description": "Referenced generated test not found"},
        413: {"model": ErrorResponse, "description": "Code exceeds size limit"},
    },
)
async def validate_tests(
    payload: TestValidateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TestValidationService = Depends(get_test_validation_service),
) -> TestValidateResponse:
    """Validate test syntax/AST structure and execute strictly inside Docker when enabled."""
    return service.validate_tests(db, current_user, payload)
