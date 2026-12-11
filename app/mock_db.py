# --- DATOS INICIALES EN MEMORIA (Proyectos 1:N Tareas, y Dependencias entre Tareas) ---


from datetime import datetime, timezone
from app.schemas import TaskPriority, TaskStatus

PROJECTS = [
    {
        "id": 1,
        "name": "Cloud Migration 2026",
        "is_active": True,
        "code": "PRJ-2026",
        "created_at": datetime(2024, 6, 1, 10, 0, tzinfo=timezone.utc),
    },
    {
        "id": 2,
        "name": "Mobile App Redesign",
        "is_active": True,
        "code": "DSW-2027",
        "created_at": datetime(2024, 6, 1, 10, 0, tzinfo=timezone.utc),
    },
]

TASKS = [
    {
        "id": 1,
        "title": "Architecture & Security Audit",
        "status": TaskStatus.COMPLETED,
        "priority": TaskPriority.HIGH,
        "project_id": 1,
        "is_start_node": True,
        "is_end_node": False,
        "depends_on": [],  # Tarea de inicio: no depende de ninguna otra
        "assignees": ["ana.dev", "carlos.sec"],
        "estimated_hours": 10,
        "created_at": datetime(2024, 6, 1, 10, 0, tzinfo=timezone.utc),
        "attachments": [],
        "_internal_audit": "CONFIDENTIAL_AUTO",  # Ocultado automáticamente por TaskPublic
    },
    {
        "id": 2,
        "title": "Database Schema Provisioning",
        "status": TaskStatus.IN_PROGRESS,
        "priority": TaskPriority.HIGH,
        "project_id": 1,
        "is_start_node": False,
        "is_end_node": False,
        "depends_on": [1],  # Requiere que la Tarea 1 esté completada
        "assignees": ["ana.dev"],
        "estimated_hours": 8,
        "created_at": datetime(2024, 6, 1, 14, 0, tzinfo=timezone.utc),
        "attachments": [],
        "_internal_audit": "CONFIDENTIAL_AUTO",  # Ocultado automáticamente por TaskPublic
    },
    {
        "id": 3,
        "title": "Final Production Deployment",
        "status": TaskStatus.PENDING,
        "priority": TaskPriority.MEDIUM,
        "project_id": 1,
        "is_start_node": False,
        "is_end_node": True,
        "depends_on": [1, 2],  # Tarea final: depende de las tareas 1 y 2
        "assignees": ["carlos.sec", "elena.ops"],
        "estimated_hours": 6,
        "created_at": datetime(2024, 6, 2, 1, 0, tzinfo=timezone.utc),
        "attachments": [],
        "_internal_audit": "CONFIDENTIAL_AUTO",  # Ocultado automáticamente por TaskPublic
    },
]
