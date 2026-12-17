import uuid
from typing import Annotated
from pathlib import Path as FilePath
from fastapi import APIRouter, HTTPException, Path, Query, status, File, UploadFile
from sqlmodel import select
from app.database import SessionDep
from app.models import Attachment, utc_now
from app.schemas import AttachmentPublic
from app.config import get_settings
from app.annotates import AttachmentIdPath, TaskIdPath
from app.dependencies import TaskDep

router = APIRouter(
    prefix="/tasks/{task_id}/attachments",
    tags=["Attachments"],
    responses={404: {"description": "Attachment not found"}},
)

settings = get_settings()
MAX_FILE_SIZE_BYTES = settings.max_upload_size_mb * 1024 * 1024


@router.post(
    "",
    response_model=AttachmentPublic,
    status_code=status.HTTP_201_CREATED,
)
async def upload_task_attachment(
    task: TaskDep,
    file: Annotated[
        UploadFile,
        File(description="PDF document (technical spec or evidence, max 5 MB)"),
    ],
    session: SessionDep,
) -> Attachment:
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
    stored_filename = f"task_{task.id}_{uuid.uuid4().hex}.pdf"
    destination_path = settings.upload_dir / stored_filename
    destination_path.write_bytes(content)

    # Guardar en Base de datos
    attachment_record = Attachment(
        task_id=task.id,
        original_filename=safe_original_name,
        stored_filename=stored_filename,
        content_type=file.content_type,
        file_size_bytes=file_size,
        uploaded_at=utc_now(),
    )
    session.add(attachment_record)
    session.commit()
    session.refresh(attachment_record)
    return attachment_record


@router.get(
    "",
    response_model=list[AttachmentPublic],
)
async def get_task_attachments(task: TaskDep, session: SessionDep) -> list[Attachment]:
    return list(
        session.exec(select(Attachment).where(Attachment.task_id == task.id)).all()
    )


@router.delete(
    "/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_task_attachment(
    task: TaskDep, attachment_id: AttachmentIdPath, session: SessionDep
) -> None:

    stmt = select(Attachment).where(Attachment.id == attachment_id)
    attachment = session.exec(stmt).first()

    if attachment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Attachment {attachment_id} not found in task {task.id}",
        )

    # Borrado físico seguro en disco (no falla si el archivo ya no existía)
    file_to_remove = settings.upload_dir / attachment.stored_filename
    file_to_remove.unlink(missing_ok=True)

    session.delete(attachment)
    session.commit()
