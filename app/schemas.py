from datetime import datetime
from enum import StrEnum
from typing import Self
from pydantic import BaseModel, Field, field_validator, model_validator


class TaskStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"


class TaskPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AttachmentPublic(BaseModel):
    """Public metadata of a PDF document attached to a task."""

    id: int
    task_id: int
    original_filename: str
    stored_filename: str
    content_type: str
    file_size_bytes: int
    uploaded_at: datetime


class TaskBase(BaseModel):
    """Shared properties and validation rules across Task DTOs."""

    title: str = Field(
        ...,
        min_length=5,
        max_length=120,
        description="Concise and descriptive title of the task",
        examples=["Configure OAuth2 JWT Authentication"],
    )
    description: str | None = Field(
        default=None,
        max_length=1000,
        description="Detailed technical specifications and acceptance criteria",
        examples=["Implement PyJWT token generation and Argon2 password hashing."],
    )
    priority: TaskPriority = Field(
        default=TaskPriority.MEDIUM,
        description="Execution urgency level of the task",
    )
    estimated_hours: int = Field(
        default=4,
        gt=0,
        le=200,
        description="Estimated effort in hours (between 1 and 200)",
        examples=[8],
    )
    project_id: int = Field(
        ...,
        gt=0,
        description="ID of the parent project this task belongs to (1:N relationship)",
        examples=[1],
    )
    is_start_node: bool = Field(
        default=False,
        description="True if this task initiates the project workflow",
    )
    is_end_node: bool = Field(
        default=False,
        description="True if this task closes the project workflow",
    )
    depends_on: list[int] = Field(
        default_factory=list,
        description="List of predecessor task IDs that must be completed first",
        examples=[[1, 2]],
    )
    assignees: list[str] = Field(
        default_factory=list,
        description="List of usernames assigned to execute this task",
        examples=[["ana.dev", "carlos.sec"]],
    )

    # --- 1. VALIDADOR DE CAMPO: Limpiar y normalizar usuarios asignados ---
    @field_validator("assignees")
    @classmethod
    def normalize_assignees(cls, v: list[str]) -> list[str]:
        cleaned: list[str] = []
        for username in v:
            normalized = username.strip().lower()
            if len(normalized) < 3:
                raise ValueError(
                    "Each assignee username must have at least 3 characters"
                )
            if normalized not in cleaned:
                cleaned.append(normalized)
        return cleaned

    # --- 2. VALIDADOR DE CAMPO: IDs de dependencias positivos y sin duplicados ---
    @field_validator("depends_on")
    @classmethod
    def validate_dependency_ids(cls, v: list[int]) -> list[int]:
        if any(dep_id <= 0 for dep_id in v):
            raise ValueError("All dependency task IDs must be positive integers (> 0)")
        # Eliminar duplicados manteniendo el orden original
        return list(dict.fromkeys(v))

    # --- 3. VALIDADOR DE MODELO: Reglas cruzadas del flujo secuencial ---
    @model_validator(mode="after")
    def check_workflow_consistency(self) -> Self:
        if self.is_start_node and self.depends_on:
            raise ValueError(
                "A start node task (is_start_node=True) cannot have prior dependencies"
            )

        if self.is_start_node and self.is_end_node:
            raise ValueError(
                "A task cannot be both the start node and the end node simultaneously"
            )

        return self


class TaskCreate(TaskBase):
    """Schema for creating a new task (POST). Prevents Mass Assignment of id or status."""

    pass


class TaskUpdate(BaseModel):
    """Schema for partial updates (PATCH). All fields are optional."""

    title: str | None = Field(default=None, min_length=5, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    estimated_hours: int | None = Field(default=None, gt=0, le=200)
    depends_on: list[int] | None = None
    assignees: list[str] | None = None


class TaskPublic(TaskBase):
    """Schema returned to the client (response_model). Never exposes internal fields."""

    id: int
    status: TaskStatus
    created_at: datetime
    attachments: list[AttachmentPublic] = Field(default_factory=list)


class ProjectBase(BaseModel):
    """Shared properties and validation rules across Project DTOs."""

    code: str = Field(
        ...,
        pattern=r"^[A-Z0-9\-]{3,10}$",
        description="Code of the project",
        examples=["PRJ-2026"],
    )

    name: str = Field(
        ...,
        min_length=5,
        max_length=100,
        description="Concise and descriptive name of the project",
        examples=["Customer Relationship Manager"],
    )

    description: str | None = Field(
        default=None,
        max_length=500,
        description="Detailed technical specifications and acceptance criteria",
        examples=["Application for managing all customer relationships."],
    )


class ProjectCreate(ProjectBase):
    """Schema for creating a new project (POST)."""

    pass


class ProjectPublic(ProjectBase):
    """Schema returned to the client (response_model). Never exposes internal fields."""

    id: int
    created_at: datetime
