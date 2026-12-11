from datetime import datetime, timezone
from typing import Annotated
from fastapi import APIRouter, HTTPException, Path, Query, status
from app.mock_db import TASKS
from app.schemas import TaskPriority, TaskStatus, TaskCreate, TaskPublic, TaskUpdate

router = APIRouter(
    prefix="/tasks",
    tags=["Tasks"],
    responses={404: {"description": "Task not found"}},
)

TaskIdPath = Annotated[
    int,
    Path(
        gt=0,
        title="Task ID",
        description="Unique positive integer identifier of the task",
    ),
]


@router.get("", response_model=list[TaskPublic])
async def get_tasks(
    # Los valores de consulta opcionales se inicializan en None
    project_id: Annotated[
        int,
        Query(
            gt=0,
            title="Project ID",
            description="Unique positive integer identifier of the project",
        ),
    ] = None,
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
    assignee: Annotated[
        str | None,
        Query(
            min_length=3,
            max_length=30,
            description="Filter tasks assigned to a specific username",
        ),
    ] = None,
    search: Annotated[
        str | None,
        Query(max_length=50, description="Case-insensitive search by task title"),
    ] = None,
    # Parámetros de paginación robustos
    skip: Annotated[
        int, Query(ge=0, description="Number of tasks to skip (offset)")
    ] = 0,
    limit: Annotated[
        int, Query(ge=1, le=100, description="Maximum number of tasks to return")
    ] = 20,
) -> list[dict]:
    """Retrieve all tasks."""
    filtered_tasks = TASKS

    if project_id:
        filtered_tasks = [t for t in filtered_tasks if t["project_id"] == project_id]

    if status:
        filtered_tasks = [t for t in filtered_tasks if t["status"] == status]

    if priority:
        filtered_tasks = [t for t in filtered_tasks if t["priority"] == priority]

    if assignee:
        filtered_tasks = [t for t in filtered_tasks if assignee in t["assignees"]]

    if search:
        search_lower = search.lower()
        filtered_tasks = [t for t in filtered_tasks if search_lower in t["title"]]

    return filtered_tasks[skip : skip + limit]


# 1. Ruta estática (¡siempre antes que /tasks/{task_id}!)
@router.get("/start-nodes", response_model=list[TaskPublic])
async def get_start_node_tasks() -> list[dict]:
    """Retrieve all initial tasks (start nodes) that have no prior dependencies."""
    return [task for task in TASKS if task["is_start_node"]]


# 2. Ruta dinámica: Obtener una tarea por su ID o devolver 404 Not Found
@router.get("/{task_id}", response_model=TaskPublic)
async def get_task_by_id(task_id: TaskIdPath) -> dict:
    """Retrieve a single task by its unique ID. Raises 404 if not found."""
    for task in TASKS:
        if task["id"] == task_id:
            return task

    # Si termina el bucle sin éxito, lanzamos un error HTTP 404 en formato JSON
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Task with id {task_id} not found",
    )


@router.get("/{task_id}/dependencies", response_model=list[TaskPublic])
async def get_tasks_dependencies(task_id: TaskIdPath) -> list[dict]:
    """List of tasks that task id depends on."""
    for task in TASKS:
        if task["id"] == task_id:
            if task["is_start_node"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Task with id {task_id} is a start node",
                )
            dependencies_id = task["depends_on"]
            return [t for t in TASKS if t["id"] in dependencies_id]

    # Si termina el bucle sin éxito, lanzamos un error HTTP 404 en formato JSON
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Task with id {task_id} not found",
    )


@router.get("/{task_id}/readiness")
async def is_task_ready(task_id: TaskIdPath) -> dict:
    """Return if the task is ready to start (All tasks that depends are completed)"""
    can_start = True
    blocking_task_ids = []
    for task in TASKS:
        if task["id"] == task_id:
            if not task["is_start_node"]:
                dependencies_id = task["depends_on"]
                for task_dep in TASKS:
                    if (
                        task_dep["id"] in dependencies_id
                        and task_dep["status"] != "completed"
                    ):
                        can_start = False
                        blocking_task_ids.append(task_dep["id"])

            return {
                "task_id": task_id,
                "title": task["title"],
                "can_start": can_start,
                "blocking_task_ids": blocking_task_ids,
            }

    # Si termina el bucle sin éxito, lanzamos un error HTTP 404 en formato JSON
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Task with id {task_id} not found",
    )


@router.post(
    "",
    tags=["Tasks"],
    response_model=TaskPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_task(task_in: TaskCreate) -> dict:
    """Create a new task in pending status and assign a server-generated ID."""
    new_id = max((t["id"] for t in TASKS), default=0) + 1

    # Convertimos el DTO de entrada a diccionario y añadimos los campos del servidor
    new_task = {
        **task_in.model_dump(),
        "id": new_id,
        "status": TaskStatus.PENDING,
        "created_at": datetime.now(timezone.utc),
        "attachments": [],
        "_internal_audit": "CONFIDENTIAL_AUTO",
    }
    TASKS.append(new_task)
    return (
        new_task  # FastAPI filtra "_internal_audit" gracias a response_model=TaskPublic
    )


# --- 2. UPDATE PARCIAL: Modificar solo los campos enviados (PATCH /tasks/{task_id}) ---
@router.patch(
    "/{task_id}",
    response_model=TaskPublic,
    tags=["Tasks"],
)
async def update_task(task_id: TaskIdPath, task_in: TaskUpdate) -> dict:
    """Partially update an existing task using exclude_unset=True."""
    for task in TASKS:
        if task["id"] == task_id:
            # Extraemos SOLO las propiedades que el cliente envió en su JSON
            update_data = task_in.model_dump(exclude_unset=True)
            task.update(update_data)
            return task

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Task with id {task_id} not found",
    )


# --- 3. DELETE: Eliminar una tarea (DELETE /tasks/{task_id} -> 204 No Content) ---
@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Tasks"],
)
async def delete_task(task_id: TaskIdPath) -> None:
    """Delete a task by ID. Returns 204 No Content with an empty body."""
    for index, task in enumerate(TASKS):
        if task["id"] == task_id:
            dependent_ids = [t["id"] for t in TASKS if task_id in t["depends_on"]]
            if dependent_ids:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Cannot delete task {task_id} because tasks {dependent_ids} depend on it",
                )
            TASKS.pop(index)
            return None

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Task with id {task_id} not found",
    )
