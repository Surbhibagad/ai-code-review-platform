"""Review history and detail endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_review_service
from app.database.session import get_db
from app.models.user import User
from app.schemas.common import ErrorResponse
from app.schemas.review import (
    DeleteReviewResponse,
    ReviewDetailResponse,
    ReviewHistoryResponse,
)
from app.services.review_service import ReviewService

router = APIRouter(prefix="/reviews", tags=["Review History"])


@router.get(
    "",
    response_model=ReviewHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="List paginated code review history",
)
async def list_reviews(
    page: int = Query(default=1, ge=1, description="1-based page number"),
    page_size: int = Query(default=10, ge=1, le=50, description="Items per page"),
    language: str | None = Query(default=None, description="Optional language filter"),
    severity: str | None = Query(default=None, description="Optional severity filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    review_service: ReviewService = Depends(get_review_service),
) -> ReviewHistoryResponse:
    """Return paginated historical code reviews owned by the active user."""
    return review_service.list_reviews(
        db,
        current_user,
        page=page,
        page_size=page_size,
        language=language,
        severity=severity,
    )


@router.get(
    "/{review_id}",
    response_model=ReviewDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full details of a stored code review",
    responses={
        403: {"model": ErrorResponse, "description": "Forbidden"},
        404: {"model": ErrorResponse, "description": "Review not found"},
    },
)
async def get_review_detail(
    review_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    review_service: ReviewService = Depends(get_review_service),
) -> ReviewDetailResponse:
    """Fetch source code, findings, complexity, and generated tests for a review."""
    return review_service.get_review_detail(db, current_user, review_id)


@router.delete(
    "/{review_id}",
    response_model=DeleteReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete a stored code review",
    responses={
        403: {"model": ErrorResponse, "description": "Forbidden"},
        404: {"model": ErrorResponse, "description": "Review not found"},
    },
)
async def delete_review(
    review_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    review_service: ReviewService = Depends(get_review_service),
) -> DeleteReviewResponse:
    """Delete a review record owned by the active user."""
    return review_service.delete_review(db, current_user, review_id)
