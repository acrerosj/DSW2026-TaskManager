import uuid
from datetime import datetime, timezone
from pathlib import Path as FilePath
from typing import Annotated
from fastapi import FastAPI, HTTPException, Path, Query, status, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.mock_db import TASKS, PROJECTS
from app.routers import tasks


from app.schemas import (
    TaskCreate,
    TaskPriority,
    TaskPublic,
    TaskStatus,
    TaskUpdate,
    AttachmentPublic,
    ProjectPublic,
    ProjectCreate,
)

settings = get_settings()

# Constantes de almacenamiento (en el Subcapítulo 3.5 las llevaremos a .env con pydantic-settings)
# UPLOAD_DIR = FilePath("uploads/pdfs")
# UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
# MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB máximo

app = FastAPI(
    title=settings.app_name,
    version=settings.api_version,
    debug=settings.debug,
)

app.include_router(tasks.router)

origins = ["http://localhost:5500"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
MAX_FILE_SIZE_BYTES = settings.max_upload_size_mb * 1024 * 1024


# Alias reutilizables con Annotated para validar IDs positivos en las rutas
TaskIdPath = Annotated[
    int,
    Path(
        gt=0,
        title="Task ID",
        description="Unique positive integer identifier of the task",
    ),
]
ProjectIdPath = Annotated[
    int,
    Path(
        gt=0,
        title="Project ID",
        description="Unique positive integer identifier of the project",
    ),
]
AttachmentIdPath = Annotated[
    int,
    Path(
        gt=0,
        title="Attachment ID",
        description="Unique positive integer identifier of the attachment",
    ),
]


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


# 3. Ruta anidada (Relación 1:N): Obtener las tareas de un proyecto concreto
@app.get("/projects/{project_id}/tasks", tags=["Projects"])
async def get_tasks_by_project(project_id: ProjectIdPath) -> list[dict]:
    """List all tasks belonging to a specific project ID."""
    # Primero verificamos si el proyecto padre existe
    project_exists = any(p["id"] == project_id for p in PROJECTS)
    if not project_exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project with id {project_id} not found",
        )

    return [task for task in TASKS if task["project_id"] == project_id]


@app.post(
    "/tasks/{task_id}/attachments",
    response_model=AttachmentPublic,
    status_code=status.HTTP_201_CREATED,
    tags=["Attachments"],
)
async def upload_task_attachment(
    task_id: TaskIdPath,
    file: Annotated[
        UploadFile,
        File(description="PDF document (technical spec or evidence, max 5 MB)"),
    ],
) -> dict:
    """Attach a validated PDF file to an existing task."""
    # 0. Verificar que la tarea destino existe
    target_task = next((t for t in TASKS if t["id"] == task_id), None)
    if not target_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task with id {task_id} not found",
        )

    # 1ª Barrera: Validar tipo MIME y extensión .pdf
    safe_original_name = FilePath(file.filename or "document.pdf").name
    if (
        file.content_type != "application/pdf"
        or not safe_original_name.lower().endswith(".pdf")
    ):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only valid PDF files (application/pdf) are allowed",
        )

    # Leer los bytes de forma asíncrona sin bloquear el Event Loop
    content = await file.read()

    # 2ª Barrera: Controlar tamaño máximo permitido (máx. 5 MB y no vacío)
    file_size = len(content)
    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file cannot be empty",
        )
    if file_size > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the maximum allowed size of {MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB",
        )

    # 3ª Barrera: Verificar Magic Bytes reales de un documento PDF (%PDF-)
    if not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PDF file signature (corrupted or spoofed file)",
        )

    # 4ª Barrera: Renombrar con UUID4 para evitar Path Traversal y colisiones en disco
    stored_filename = f"task_{task_id}_{uuid.uuid4().hex}.pdf"
    destination_path = settings.upload_dir / stored_filename
    destination_path.write_bytes(content)

    # Registrar los metadatos en la lista de adjuntos de la tarea
    attachment_id = len(target_task["attachments"]) + 1
    attachment_record = {
        "id": attachment_id,
        "task_id": task_id,
        "original_filename": safe_original_name,
        "stored_filename": stored_filename,
        "content_type": file.content_type,
        "file_size_bytes": file_size,
        "uploaded_at": datetime.now(timezone.utc),
    }
    target_task["attachments"].append(attachment_record)
    return attachment_record


@app.get(
    "/projects",
    tags=["Projects"],
    response_model=list[ProjectPublic],
)
async def get_projects() -> list[dict]:
    filtered_projects = PROJECTS
    return filtered_projects


@app.post(
    "/projects",
    tags=["Projects"],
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


@app.get(
    "/tasks/{task_id}/attachments",
    response_model=list[AttachmentPublic],
    tags=["Attachments"],
)
async def get_task_attachments(
    task_id: TaskIdPath,
):
    # 0. Verificar que la tarea destino existe
    target_task = next((t for t in TASKS if t["id"] == task_id), None)
    if not target_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task with id {task_id} not found",
        )

    return target_task["attachments"]


@app.delete(
    "/tasks/{task_id}/attachments/{attachment_id}",
    tags=["Attachments"],
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_task_attachment(
    task_id: TaskIdPath, attachment_id: AttachmentIdPath
) -> None:
    target_task = next((t for t in TASKS if t["id"] == task_id), None)
    if not target_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task with id {task_id} not found",
        )

    attachments = target_task["attachments"]
    attachment_index = next(
        (i for i, att in enumerate(attachments) if att["id"] == attachment_id),
        None,
    )

    if attachment_index is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Attachment {attachment_id} not found in task {task_id}",
        )

    attachment = attachments.pop(attachment_index)

    # Borrado físico seguro en disco (no falla si el archivo ya no existía)
    file_to_remove = settings.upload_dir / attachment["stored_filename"]
    file_to_remove.unlink(missing_ok=True)

    return None
