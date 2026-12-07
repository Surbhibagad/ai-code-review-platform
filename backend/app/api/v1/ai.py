"""AI provider status endpoint."""

from fastapi import APIRouter, Depends, status

from app.ai.base import AIProvider
from app.api.dependencies import get_ai_provider
from app.schemas.ai import AIStatusResponse

router = APIRouter(prefix="/ai", tags=["AI Provider"])


@router.get(
    "/status",
    response_model=AIStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Check local AI provider (Ollama) availability and installed models",
)
async def get_ai_status(
    provider: AIProvider = Depends(get_ai_provider),
) -> AIStatusResponse:
    """Return reachability, configured model, and locally available Ollama models."""
    return provider.get_status()
