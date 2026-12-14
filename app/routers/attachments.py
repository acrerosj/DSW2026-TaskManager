import uuid
from datetime import datetime, timezone
from typing import Annotated
from pathlib import Path as FilePath
from fastapi import APIRouter, HTTPException, Path, Query, status, File, UploadFile
from app.schemas import AttachmentPublic
from app.mock_db import TASKS
from app.config import get_settings
from app.annotates import AttachmentIdPath, TaskIdPath
from app.dependencies import TaskDep

router = APIRouter(
    prefix="/attachments",
    tags=["Attachments"],
    responses={404: {"description": "Attachment not found"}},
)

settings = get_settings()
MAX_FILE_SIZE_BYTES = settings.max_upload_size_mb * 1024 * 1024


@router.post(
    "/tasks/{task_id}/attachments",
    response_model=AttachmentPublic,
    status_code=status.HTTP_201_CREATED,
)
async def upload_task_attachment(
    task: TaskDep,
    file: Annotated[
        UploadFile,
        File(description="PDF document (technical spec or evidence, max 5 MB)"),
    ],
) -> dict:
    """Attach a validated PDF file to an existing task."""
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
    stored_filename = f"task_{task['id']}_{uuid.uuid4().hex}.pdf"
    destination_path = settings.upload_dir / stored_filename
    destination_path.write_bytes(content)

    # Registrar los metadatos en la lista de adjuntos de la tarea
    attachment_id = len(task["attachments"]) + 1
    attachment_record = {
        "id": attachment_id,
        "task_id": task["id"],
        "original_filename": safe_original_name,
        "stored_filename": stored_filename,
        "content_type": file.content_type,
        "file_size_bytes": file_size,
        "uploaded_at": datetime.now(timezone.utc),
    }
    task["attachments"].append(attachment_record)
    return attachment_record


@router.get(
    "/tasks/{task_id}/attachments",
    response_model=list[AttachmentPublic],
)
async def get_task_attachments(
    task: TaskDep,
):
    return task["attachments"]


@router.delete(
    "/tasks/{task_id}/attachments/{attachment_id}",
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
