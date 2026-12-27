from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agent.tools import record_worker_observation
from backend.database import get_db
from backend.models.task import Task
from backend.schemas.evidence import ObservationCreateRequest

logger = logging.getLogger(__name__)

router = APIRouter(tags=["observations"])

_VALID_SOURCES = {"VOICE", "MANUAL"}


@router.post("/tasks/{task_id}/observations")
async def create_observation(
    task_id: int,
    payload: ObservationCreateRequest,
    db: AsyncSession = Depends(get_db),
):
    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    source = (payload.source or "VOICE").upper()
    if source not in _VALID_SOURCES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid observation source '{payload.source}'. Must be VOICE or MANUAL.",
        )

    try:
        result = await record_worker_observation(
            db=db,
            task_id=task_id,
            original_transcript=payload.original_transcript,
            language=payload.language,
            source=source,
            edited_text=payload.edited_text,
            checklist_item_key=payload.checklist_item_key,
        )
        await db.commit()
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("Failed to save observation for task %s", task_id)
        raise HTTPException(
            status_code=500,
            detail="Observation could not be saved. Please retry.",
        )
