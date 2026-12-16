from typing import Annotated
from fastapi import Depends, HTTPException, Path, Query, status

from app.config import Settings, get_settings

# from app.mock_db import PROJECTS, TASKS
from app.models import Project, Task
from app.database import SessionDep

# --- 1. ALIAS DE PARÁMETROS DE RUTA COMPARTIDOS ---
TaskIdPath = Annotated[int, Path(gt=0, description="Unique positive task ID")]
ProjectIdPath = Annotated[int, Path(gt=0, description="Unique positive project ID")]

# --- 2. DEPENDENCIA DE CONFIGURACIÓN CACHEADA ---
SettingsDep = Annotated[Settings, Depends(get_settings)]


# --- 3. DEPENDENCIA BASADA EN CLASE PARA PAGINACIÓN REUTILIZABLE ---
class PaginationParams:
    """Shared query parameters for paginated collection endpoints."""

    def __init__(
        self,
        skip: Annotated[int, Query(ge=0, description="Number of items to skip")] = 0,
        limit: Annotated[
            int, Query(ge=1, le=100, description="Max items per page")
        ] = 20,
    ) -> None:
        self.skip = skip
        self.limit = limit


# Atajo de FastAPI: Depends() sin argumentos usa directamente la clase anotada (PaginationParams)
PaginationDep = Annotated[PaginationParams, Depends()]


# --- 4. DEPENDENCIAS DE PREVALIDACIÓN DE RECURSOS (404 AUTOMÁTICO) ---
def get_task_or_404(task_id: TaskIdPath, session: SessionDep) -> dict:
    """Resolve a task by path ID or abort the request with HTTP 404."""
    # task = next((t for t in TASKS if t["id"] == task_id), None)
    task = session.get(Task, task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task with id {task_id} not found",
        )
    return task


def get_project_or_404(project_id: ProjectIdPath, session: SessionDep) -> dict:
    """Resolve a project by path ID or abort the request with HTTP 404."""
    # project = next((p for p in PROJECTS if p["id"] == project_id), None)
    project = session.get(Project, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project with id {project_id} not found",
        )
    return project


TaskDep = Annotated[dict, Depends(get_task_or_404)]
ProjectDep = Annotated[dict, Depends(get_project_or_404)]
