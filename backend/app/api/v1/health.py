"""Liveness and readiness probe endpoints."""

import asyncio
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.database import DatabaseManager, db_manager
from app.core.redis import RedisManager, redis_manager

router = APIRouter(tags=["system"])


class LivenessResponse(BaseModel):
    """Schema for application liveness response."""

    status: Literal["ok"]


class DependencyChecks(BaseModel):
    """Individual dependency readiness statuses."""

    database: Literal["ok", "error"]
    redis: Literal["ok", "error"]


class ReadinessResponse(BaseModel):
    """Schema for application readiness response."""

    status: Literal["ready", "not_ready"]
    checks: DependencyChecks


def get_db_manager() -> DatabaseManager:
    """Dependency returning the DatabaseManager singleton."""
    return db_manager


def get_redis_manager() -> RedisManager:
    """Dependency returning the RedisManager singleton."""
    return redis_manager


@router.get(
    "/health",
    response_model=LivenessResponse,
    status_code=status.HTTP_200_OK,
    summary="Application liveness check",
)
async def health_check() -> LivenessResponse:
    """Return basic process liveness status without hitting external dependencies."""
    return LivenessResponse(status="ok")


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={
        status.HTTP_200_OK: {"model": ReadinessResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse},
    },
    summary="Application readiness check",
)
async def readiness_check(
    db: Annotated[DatabaseManager, Depends(get_db_manager)],
    redis: Annotated[RedisManager, Depends(get_redis_manager)],
) -> JSONResponse:
    """Verify PostgreSQL and Redis connectivity for service readiness."""
    db_ok, redis_ok = await asyncio.gather(
        db.check_health(),
        redis.check_health(),
    )

    all_ready = db_ok and redis_ok
    payload = ReadinessResponse(
        status="ready" if all_ready else "not_ready",
        checks=DependencyChecks(
            database="ok" if db_ok else "error",
            redis="ok" if redis_ok else "error",
        ),
    )
    http_status = (
        status.HTTP_200_OK if all_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    )
    return JSONResponse(status_code=http_status, content=payload.model_dump())
