from datetime import datetime, timezone
from sqlalchemy import JSON
from sqlmodel import Field, Relationship, SQLModel

from app.schemas import TaskPriority, TaskStatus


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Project(SQLModel, table=True):
    """Relational table for TaskFlow projects."""

    __tablename__ = "projects"

    id: int | None = Field(default=None, primary_key=True)
    code: str = Field(unique=True, index=True, max_length=10)
    name: str = Field(max_length=100)
    description: str | None = Field(default=None, max_length=500)
    created_at: datetime = Field(default_factory=utc_now)

    # Relación 1:N hacia las tareas del proyecto
    tasks: list["Task"] = Relationship(back_populates="project")


class Task(SQLModel, table=True):
    """Relational table for workflow tasks belonging to a project."""

    __tablename__ = "tasks"

    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(index=True, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    status: TaskStatus = Field(default=TaskStatus.PENDING, index=True)
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM)
    estimated_hours: int = Field(default=4)
    is_start_node: bool = Field(default=False)
    is_end_node: bool = Field(default=False)

    # Columnas JSON para listas dinámicas del flujo de trabajo
    depends_on: list[int] = Field(default_factory=list, sa_type=JSON)
    assignees: list[str] = Field(default_factory=list, sa_type=JSON)
    created_at: datetime = Field(default_factory=utc_now)

    # Clave foránea (FK) y relaciones bidireccionales
    project_id: int = Field(foreign_key="projects.id", index=True)
    project: Project | None = Relationship(back_populates="tasks")
    attachments: list["Attachment"] = Relationship(back_populates="task")


class Attachment(SQLModel, table=True):
    """Relational table storing metadata of PDF documents attached to tasks."""

    __tablename__ = "attachments"

    id: int | None = Field(default=None, primary_key=True)
    original_filename: str = Field(max_length=255)
    stored_filename: str = Field(unique=True, max_length=255)
    content_type: str = Field(default="application/pdf", max_length=100)
    file_size_bytes: int
    uploaded_at: datetime = Field(default_factory=utc_now)

    # Clave foránea hacia la tarea propietaria
    task_id: int = Field(foreign_key="tasks.id", index=True)
    task: Task | None = Relationship(back_populates="attachments")
