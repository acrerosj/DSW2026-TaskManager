from collections.abc import Generator
from typing import Annotated
from fastapi import Depends
from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings

settings = get_settings()

# En SQLite es obligatorio desactivar check_same_thread para soportar múltiples hilos en FastAPI
connect_args = (
    {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
)

engine = create_engine(
    settings.database_url,
    echo=settings.debug,  # Muestra las sentencias SQL reales en consola cuando DEBUG=true
    connect_args=connect_args,
)


def create_db_and_tables() -> None:
    """Create all SQLModel tables registered in metadata if they do not exist."""
    # Importamos app.models para asegurar que Project, Task y Attachment están registrados
    import app.models  # noqa: F401

    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    """Provide a transactional SQLModel session per HTTP request."""
    with Session(engine) as session:
        yield session


# Alias listo para inyectar en cualquier endpoint o dependencia
SessionDep = Annotated[Session, Depends(get_session)]
