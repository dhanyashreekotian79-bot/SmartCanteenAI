"""FastAPI application entry point for SmartCanteen AI."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.database import init_db
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.ai.scheduler import start_scheduler, stop_scheduler
from app.routers import admin, admin_ops, agent, auth, food, health, notifications_analytics, student

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifecycle manager handling DB bootstrap and future scheduler startup."""
    logger.info("Starting %s v%s (%s)", settings.app_name, settings.app_version, settings.app_env)
    init_db()
    logger.info("Database schema verified at %s", settings.resolved_database_url)
    if settings.enable_scheduler:
        start_scheduler()
    yield
    stop_scheduler()
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app = FastAPI(
        title=f"{settings.app_name} API",
        description=(
            "Backend REST API for SmartCanteen AI — An Intelligent AI Agent-Based "
            "Canteen Management and Food Waste Reduction System."
        ),
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    prefix = settings.api_v1_prefix
    uploads_dir = Path(__file__).resolve().parents[1] / "data" / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    app.mount(f"{prefix}/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")

    app.include_router(health.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(food.router, prefix=prefix)
    app.include_router(student.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(admin_ops.router, prefix=prefix)
    app.include_router(notifications_analytics.router, prefix=prefix)
    app.include_router(agent.router, prefix=prefix)

    # Serve built React frontend (frontend/dist) from the exact same single URL when available
    repo_root = Path(__file__).resolve().parents[2]
    dist_dir = (repo_root / "frontend" / "dist").resolve()

    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        images_dir = dist_dir / "images"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")
        if images_dir.exists():
            app.mount("/images", StaticFiles(directory=str(images_dir)), name="frontend-images")

        @app.get("/", include_in_schema=False)
        def serve_spa_root() -> FileResponse:
            return FileResponse(dist_dir / "index.html")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa_fallback(full_path: str) -> FileResponse:
            # Never swallow missing API or documentation routes into index.html
            if full_path.startswith(("api/", "docs", "redoc")) or full_path == "openapi.json":
                raise HTTPException(status_code=404, detail="Endpoint not found.")
            candidate = (dist_dir / full_path).resolve()
            if candidate.is_file() and candidate.is_relative_to(dist_dir):
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")
    else:
        @app.get("/", include_in_schema=False)
        def root() -> dict:
            return {
                "app": settings.app_name,
                "version": settings.app_version,
                "docs": "/docs",
                "health": f"{prefix}/health",
            }

    return app


app = create_app()
