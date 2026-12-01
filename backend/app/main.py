from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.documents import router as documents_router
from app.api.v1.health import router as health_router
from app.api.v1.ingestion import router as ingestion_router
from app.api.v1.knowledge_review import router as knowledge_review_router
from app.api.v1.library import router as library_router
from app.api.v1.manufacturers import router as manufacturers_router
from app.api.v1.products import (
    attributes_router,
    categories_router,
    manufacturer_products_router,
    products_router,
)
from app.api.v1.standards import router as standards_router
from app.core.errors import AppError
from app.core.logging import RequestContextMiddleware
from config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        yield

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Fondation modulaire progressive de DIGIFLOW",
        lifespan=lifespan,
        openapi_url="/api/v1/openapi.json",
    )
    app.state.settings = settings
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.code,
                "message": exc.message,
                "request_id": getattr(request.state, "request_id", None),
                "details": exc.details,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={
                "error": "request_validation_error",
                "message": "La requête est invalide.",
                "request_id": getattr(request.state, "request_id", None),
                "details": exc.errors(),
            },
        )

    @app.exception_handler(Exception)
    async def internal_handler(request: Request, exc: Exception):
        logging.getLogger("digiflow.application").exception("unhandled_application_error")
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_error",
                "message": "Une erreur interne est survenue.",
                "request_id": getattr(request.state, "request_id", None),
            },
        )

    app.include_router(health_router, prefix="/api/v1")
    app.include_router(ingestion_router, prefix="/api/v1")
    app.include_router(knowledge_review_router, prefix="/api/v1")
    app.include_router(documents_router, prefix="/api/v1")
    app.include_router(library_router, prefix="/api/v1")
    app.include_router(manufacturers_router, prefix="/api/v1")
    app.include_router(products_router, prefix="/api/v1")
    app.include_router(manufacturer_products_router, prefix="/api/v1")
    app.include_router(categories_router, prefix="/api/v1")
    app.include_router(attributes_router, prefix="/api/v1")
    app.include_router(standards_router, prefix="/api/v1")
    return app


app = create_app()
