"""Pydantic schema for the health check endpoint."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class HealthChecks(BaseModel):
    """Status of individual subsystems reported by `/health`."""

    api: Literal["ok"]
    database: Literal["ok", "unavailable"]
    ai_mode: Literal["disabled", "configured_unverified"]
    sandbox_mode: Literal["disabled", "configured_unverified"]


class HealthResponse(BaseModel):
    """Response payload for `GET /health`."""

    status: Literal["healthy"]
    app_name: str
    version: str
    environment: str
    timestamp: datetime
    checks: HealthChecks
