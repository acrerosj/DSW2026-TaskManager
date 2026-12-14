from datetime import datetime, timezone
from typing import Annotated
from fastapi import APIRouter, HTTPException, Path, Query, status
from app.dependencies import ProjectDep
from app.mock_db import PROJECTS
from app.schemas import ProjectCreate, ProjectPublic
from app.annotates import ProjectIdPath

router = APIRouter(
    prefix="/projects",
    tags=["Projects"],
    responses={404: {"description": "Project not found"}},
)


@router.get(
    "/projects",
    response_model=list[ProjectPublic],
)
async def get_projects() -> list[dict]:
    filtered_projects = PROJECTS
    return filtered_projects


@router.get(
    "/projects/{project_id}",
    response_model=ProjectPublic,
)
async def get_project_by_id(project: ProjectDep):
    return project


@router.post(
    "/projects",
    response_model=ProjectPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_project(project_in: ProjectCreate) -> dict:
    """Create a new project and assign a server-generated ID."""
    if any(p["code"] == project_in.code for p in PROJECTS):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project code already exists",
        )

    new_id = max((p["id"] for p in PROJECTS), default=0) + 1

    # Convertimos el DTO de entrada a diccionario y añadimos los campos del servidor
    new_project = {
        **project_in.model_dump(),
        "id": new_id,
        "created_at": datetime.now(timezone.utc),
        "is_active": True,
    }
    PROJECTS.append(new_project)
    return new_project
