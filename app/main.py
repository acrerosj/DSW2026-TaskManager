from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated
from fastapi import FastAPI, Path
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.routers import tasks, projects, attachments
from app.database import create_db_and_tables, engine


settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    create_db_and_tables()
    yield

    engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version=settings.api_version,
    debug=settings.debug,
    lifespan=lifespan,
)

app.include_router(tasks.router)
app.include_router(projects.router)
app.include_router(attachments.router)

origins = ["http://localhost:5500"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["System"])
async def health_check() -> dict:
    """Return service status and active environment configuration."""
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "version": settings.api_version,
        "environment": settings.environment,
        "max_upload_size_mb": settings.max_upload_size_mb,
    }
