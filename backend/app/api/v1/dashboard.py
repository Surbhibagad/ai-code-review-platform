"""Dashboard analytics endpoint computing real metrics from stored reviews."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_review_service
from app.database.session import get_db
from app.models.user import User
from app.schemas.review import DashboardMetricsResponse
from app.services.review_service import ReviewService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "/metrics",
    response_model=DashboardMetricsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get code quality metrics and trends from stored reviews",
)
async def get_dashboard_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    review_service: ReviewService = Depends(get_review_service),
) -> DashboardMetricsResponse:
    """Aggregate real review, severity, and daily trend counts from the database."""
    return review_service.get_dashboard_metrics(db, current_user)
