from fastapi import APIRouter, HTTPException, status
from sqlmodel import select

from app.database import SessionDep
from app.dependencies import ProjectDep
from app.models import Project, Task
from app.schemas import ProjectCreate, ProjectPublic, TaskPublic

router = APIRouter(
    prefix="/projects",
    tags=["Projects"],
    responses={404: {"description": "Project not found"}},
)


@router.get(
    "",
    response_model=list[ProjectPublic],
)
async def get_projects(session: SessionDep) -> list[Project]:
    """Return all the projects"""
    stmt = select(Project)
    return list(session.exec(stmt).all())


@router.get(
    "/{project_id}",
    response_model=ProjectPublic,
)
async def get_project_by_id(project: ProjectDep) -> Project:
    """Return the project by id"""
    return project


@router.post(
    "",
    response_model=ProjectPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_project(project_in: ProjectCreate, session: SessionDep) -> Project:
    """Create a new project and assign a server-generated ID."""
    existing = session.exec(
        select(Project).where(Project.code == project_in.code)
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project code already exists",
        )

    new_project = Project.model_validate(project_in)
    session.add(new_project)
    session.commit()
    session.refresh(new_project)
    return new_project


@router.get("/{project_id}/tasks", response_model=list[TaskPublic])
async def get_tasks_by_project(project: ProjectDep, session: SessionDep) -> list[Task]:
    """List all tasks belonging to a specific project ID."""
    return list(session.exec(select(Task).where(Task.project_id == project.id)).all())
