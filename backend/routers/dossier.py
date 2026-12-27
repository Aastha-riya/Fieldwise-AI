from __future__ import annotations

import logging
import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.database import get_db
from backend.models.dossier import TaskDossier
from backend.models.task import Task, TaskStatus
from backend.pdf.dossier_generator import generate_dossier
from backend.schemas.dossier import DossierResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["dossier"])

_ALLOWED_STATUSES = {TaskStatus.READY_FOR_REVIEW, TaskStatus.ESCALATED}


@router.post("/tasks/{task_id}/dossier", response_model=DossierResponse)
async def create_dossier(
    task_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Generate a PDF dossier for a task that is READY_FOR_REVIEW or ESCALATED."""
    settings = get_settings()

    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    if task.status not in _ALLOWED_STATUSES:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Cannot generate dossier: task status is '{task.status.value}'. "
                "Task must be READY_FOR_REVIEW or ESCALATED."
            ),
        )

    # Eager-load all required relationships before passing to generator
    from sqlalchemy.orm import selectinload
    from backend.models.task import ChecklistItem

    task_result_loaded = await db.execute(
        select(Task)
        .options(
            selectinload(Task.checklist_items).selectinload(
                ChecklistItem.evidence_records
            ),
            selectinload(Task.evidence_records),
            selectinload(Task.observations),
            selectinload(Task.validation_results),
            selectinload(Task.contradictions),
            selectinload(Task.escalations),
        )
        .where(Task.id == task_id)
    )
    task_loaded = task_result_loaded.scalars().first()

    try:
        file_path = await generate_dossier(task_loaded, settings.UPLOAD_BASE_DIR)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    download_url = f"/api/tasks/{task_id}/dossier/download"

    record = TaskDossier(
        task_id=task_id,
        file_path=file_path,
        download_url=download_url,
    )
    db.add(record)
    await db.flush()
    await db.commit()
    await db.refresh(record)

    logger.info("Dossier created for task %d: %s", task_id, file_path)

    return DossierResponse(
        dossier_id=record.id,
        download_url=record.download_url,
        generated_at=record.generated_at,
    )


@router.get("/tasks/{task_id}/dossier/download")
async def download_dossier(
    task_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Download the most recently generated PDF dossier for a task."""
    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    dossier_result = await db.execute(
        select(TaskDossier)
        .where(TaskDossier.task_id == task_id)
        .order_by(TaskDossier.generated_at.desc())
    )
    dossier = dossier_result.scalars().first()

    if not dossier:
        raise HTTPException(
            status_code=404, detail=f"No dossier found for task {task_id}"
        )

    if not os.path.isfile(dossier.file_path):
        raise HTTPException(
            status_code=404,
            detail="Dossier file is missing from disk.",
        )

    from pathlib import Path
    from backend.processing.image_analysis import _resolve_within_base

    settings = get_settings()
    try:
        safe_path = _resolve_within_base(
            Path(settings.UPLOAD_BASE_DIR), Path(dossier.file_path)
        )
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")

    return FileResponse(
        path=str(safe_path),
        media_type="application/pdf",
        filename=f"dossier_task_{task_id}.pdf",
        headers={"X-Content-Type-Options": "nosniff"},
    )
