"""FastAPI application factory and lifespan configuration."""

import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.ai.llm.groq_client import GroqLLMService
from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.database import db_manager
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.redis import redis_manager
from app.middleware.request_context import RequestContextMiddleware

logger = get_logger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    active_settings = settings or get_settings()
    configure_logging(
        log_level=active_settings.LOG_LEVEL,
        log_format=active_settings.LOG_FORMAT,
    )

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "application_starting",
            app_env=active_settings.APP_ENV,
            api_prefix=active_settings.API_V1_PREFIX,
        )
        db_manager.init(active_settings)
        redis_manager.init(active_settings)
        groq_service = GroqLLMService(active_settings)
        application.state.settings = active_settings
        application.state.groq_service = groq_service
        try:
            yield
        finally:
            await groq_service.aclose()
            await redis_manager.close()
            await db_manager.close()
            logger.info("application_stopped")

    is_prod = active_settings.APP_ENV == "production"
    application = FastAPI(
        title=active_settings.APP_NAME,
        version="0.1.0",
        debug=active_settings.APP_DEBUG,
        docs_url=None if is_prod else "/api/docs",
        redoc_url=None if is_prod else "/api/redoc",
        openapi_url=None if is_prod else "/api/openapi.json",
        lifespan=lifespan,
    )

    application.state.settings = active_settings

    application.add_middleware(
        RequestContextMiddleware,
        max_body_bytes=active_settings.MAX_REQUEST_BODY_BYTES,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)
    application.include_router(api_v1_router, prefix=active_settings.API_V1_PREFIX)

    @application.get("/metrics", include_in_schema=False)
    async def prometheus_metrics(request: Request) -> Response:
        """Expose Prometheus metrics (protected by METRICS_AUTH_TOKEN if configured)."""
        expected = active_settings.METRICS_AUTH_TOKEN
        if expected is not None:
            auth = request.headers.get("authorization", "")
            prefix = "Bearer "
            supplied = auth[len(prefix) :] if auth.startswith(prefix) else ""
            if not secrets.compare_digest(supplied, expected.get_secret_value()):
                return Response(
                    content="Unauthorized",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return application


app = create_app()
