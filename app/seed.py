from sqlmodel import Session, select

from app.database import create_db_and_tables, engine
from app.models import Project, Task
from app.schemas import TaskPriority, TaskStatus


def seed_database() -> None:
    """Populate SQLite with initial projects and tasks if the database is empty."""
    # Garantizamos que las tablas existen aunque Uvicorn no haya arrancado aún
    create_db_and_tables()

    with Session(engine) as session:
        # Comprobación de idempotencia: si ya hay proyectos, abortamos sin duplicar
        existing_project = session.exec(select(Project)).first()
        if existing_project is not None:
            print("⚠️  La base de datos ya contiene datos. Seeding omitido.")
            return

        # 1. Crear proyectos iniciales
        proj_core = Project(
            code="TF-CORE",
            name="TaskFlow Core API",
            description="Backend principal desarrollado con FastAPI y SQLModel.",
        )
        proj_mobile = Project(
            code="TF-MOBILE",
            name="TaskFlow Mobile App",
            description="Cliente móvil multiplataforma conectado a la API REST.",
        )
        session.add_all([proj_core, proj_mobile])
        session.flush()  # Obtiene proj_core.id y proj_mobile.id sin cerrar la transacción

        # 2. Crear tareas base (sin dependencias previas)
        task_1 = Task(
            title="Diseñar esquema relacional en SQLModel",
            description="Definir tablas Project, Task y Attachment con claves foráneas.",
            status=TaskStatus.COMPLETED,
            priority=TaskPriority.HIGH,
            estimated_hours=6,
            project_id=proj_core.id,
        )
        task_2 = Task(
            title="Configurar entorno y colección de pruebas en Bruno",
            status=TaskStatus.IN_PROGRESS,
            priority=TaskPriority.MEDIUM,
            estimated_hours=4,
            project_id=proj_core.id,
        )
        session.add_all([task_1, task_2])
        session.flush()  # Obtiene task_1.id y task_2.id para enlazar dependencias

        # 3. Crear tareas dependientes (útiles para probar el error 409 al borrar)
        task_3 = Task(
            title="Implementar endpoints CRUD de tareas",
            status=TaskStatus.IN_PROGRESS,
            priority=TaskPriority.HIGH,
            estimated_hours=8,
            project_id=proj_core.id,
            depends_on=[task_1.id],
        )
        task_4 = Task(
            title="Diseñar pantalla de listado de tareas",
            status=TaskStatus.IN_PROGRESS,
            priority=TaskPriority.LOW,
            estimated_hours=5,
            project_id=proj_mobile.id,
            depends_on=[task_1.id, task_2.id],
        )
        session.add_all([task_3, task_4])

        # Confirmación atómica de todos los registros
        session.commit()
        print("✅ Base de datos poblada correctamente (2 proyectos, 4 tareas).")


if __name__ == "__main__":
    seed_database()
