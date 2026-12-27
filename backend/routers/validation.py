from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agent.tools import validate_task_evidence
from backend.database import get_db
from backend.engine.missing_evidence import get_missing_evidence
from backend.models.task import Task
from backend.models.validation import Contradiction, ValidationResult
from backend.schemas.dossier import (
    ContradictionResponse,
    MissingEvidenceResponse,
    ValidationResultResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["validation"])


@router.post("/tasks/{task_id}/validate", response_model=list[ValidationResultResponse])
async def run_validation(
    task_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Run deterministic validation for a task and return the results."""
    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    raw_results = await validate_task_evidence(db, task_id)

    # validate_task_evidence returns list[dict]; map to response schema.
    # If the engine returned ORM-backed ValidationResult rows, fetch them.
    if raw_results and isinstance(raw_results[0], dict):
        # dict path: map dict keys to ValidationResultResponse fields
        return [
            ValidationResultResponse(
                checklist_item_key=r.get("item_key", r.get("checklist_item_key", "")),
                status=r.get("status", "UNVERIFIED"),
                rule_id=r.get("rule_id"),
                reason=r.get("reason"),
                determined_by=r.get("determined_by", "DETERMINISTIC"),
            )
            for r in raw_results
        ]

    # ORM path: query fresh ValidationResult rows for the task
    vr_result = await db.execute(
        select(ValidationResult, Task)
        .join(Task, ValidationResult.task_id == Task.id)
        .where(ValidationResult.task_id == task_id)
    )
    # Simpler: just query ValidationResult rows directly
    vr_rows_result = await db.execute(
        select(ValidationResult).where(ValidationResult.task_id == task_id)
    )
    vr_rows = vr_rows_result.scalars().all()

    from backend.models.task import ChecklistItem

    responses: list[ValidationResultResponse] = []
    for vr in vr_rows:
        ci_result = await db.execute(
            select(ChecklistItem).where(ChecklistItem.id == vr.checklist_item_id)
        )
        ci = ci_result.scalars().first()
        responses.append(
            ValidationResultResponse(
                checklist_item_key=ci.item_key if ci else str(vr.checklist_item_id),
                status=vr.status.value,
                rule_id=vr.rule_id,
                reason=vr.reason,
                determined_by=vr.determined_by.value,
            )
        )
    return responses


@router.get(
    "/tasks/{task_id}/missing-evidence",
    response_model=list[MissingEvidenceResponse],
)
async def list_missing_evidence(
    task_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Return mandatory checklist items that have no satisfactory evidence."""
    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    missing = await get_missing_evidence(db, task_id)
    return [MissingEvidenceResponse(**item) for item in missing]


@router.get(
    "/tasks/{task_id}/contradictions",
    response_model=list[ContradictionResponse],
)
async def list_contradictions(
    task_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Return all Contradiction records for a task."""
    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    contr_result = await db.execute(
        select(Contradiction).where(Contradiction.task_id == task_id)
    )
    contradictions = contr_result.scalars().all()
    return contradictions
