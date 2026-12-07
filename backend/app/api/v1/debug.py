"""Debugging assistant endpoint."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_debugging_service
from app.database.session import get_db
from app.models.user import User
from app.schemas.common import ErrorResponse
from app.schemas.debugging import DebugExplainRequest, DebugExplainResponse
from app.services.debugging_service import DebuggingService

router = APIRouter(prefix="/debug", tags=["Debugging Assistant"])


@router.post(
    "/explain",
    response_model=DebugExplainResponse,
    status_code=status.HTTP_200_OK,
    summary="Explain an error message, stack trace, and optional source code",
    responses={
        400: {"model": ErrorResponse, "description": "Unsupported language"},
        404: {"model": ErrorResponse, "description": "Referenced submission not found"},
        413: {"model": ErrorResponse, "description": "Source code exceeds size limit"},
        422: {"model": ErrorResponse, "description": "Validation error"},
    },
)
async def explain_error(
    payload: DebugExplainRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: DebuggingService = Depends(get_debugging_service),
) -> DebugExplainResponse:
    """Parse tracebacks, explain common errors deterministically, and enrich with AI when available."""
    return service.explain_error(db, current_user, payload)
