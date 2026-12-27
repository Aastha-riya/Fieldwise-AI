from __future__ import annotations
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.database import get_db
from backend.models.task import Task, TaskStatus, ChecklistItem, ChecklistItemStatus
from backend.models.validation import ValidationResult, ValidationStatus
from backend.schemas.task import (
    TaskCreateRequest,
    TaskResponse,
    TaskSummaryResponse,
    ChecklistItemResponse,
)
from backend.taskpack.loader import get_task_definition
from backend.agent.tools import emit_agent_event
from backend.agent.state_machine import transition_task, InvalidTransitionError

router = APIRouter(tags=["tasks"])


@router.post("/tasks", response_model=TaskResponse, status_code=201)
async def create_task(payload: TaskCreateRequest, db: AsyncSession = Depends(get_db)):
    task_def = get_task_definition(payload.task_pack_id)
    if not task_def:
        raise HTTPException(
            status_code=404,
            detail=f"Task pack definition '{payload.task_pack_id}' not found",
        )

    task = Task(
        title=payload.title,
        description=payload.description or task_def.get("description"),
        worker_id=payload.worker_id,
        task_pack_id=payload.task_pack_id,
        status=TaskStatus.CREATED,
    )
    db.add(task)
    await db.flush()

    for item_def in task_def.get("checklist_items", []):
        ci = ChecklistItem(
            task_id=task.id,
            item_key=item_def["key"],
            label=item_def["label"],
            description=item_def.get("description"),
            mandatory=item_def.get("mandatory", True),
            evidence_type=item_def["evidence_type"],
            order_index=item_def.get("order_index", 0),
            status=ChecklistItemStatus.PENDING,
        )
        db.add(ci)

    await db.commit()
    await db.refresh(task)
    return task


@router.get("/tasks", response_model=List[TaskSummaryResponse])
async def list_tasks(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).order_by(Task.created_at.desc()))
    tasks = result.scalars().all()

    summaries = []
    for task in tasks:
        total = len([ci for ci in task.checklist_items if ci.mandatory])
        passed = 0
        if total > 0:
            mandatory_ids = {ci.id for ci in task.checklist_items if ci.mandatory}
            vr_result = await db.execute(
                select(ValidationResult.checklist_item_id).where(
                    ValidationResult.task_id == task.id,
                    ValidationResult.status == ValidationStatus.PASS,
                )
            )
            passed_ids = {cid for cid in vr_result.scalars().all() if cid in mandatory_ids}
            passed = len(passed_ids)
        progress = min(100.0, round((passed / total) * 100, 1)) if total > 0 else 0.0
        summaries.append(
            TaskSummaryResponse(
                id=task.id,
                title=task.title,
                description=task.description,
                status=task.status.value,
                worker_id=task.worker_id,
                task_pack_id=task.task_pack_id,
                created_at=task.created_at,
                updated_at=task.updated_at,
                checklist_progress=progress,
            )
        )
    return summaries


@router.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return task


@router.post("/tasks/{task_id}/start")
async def start_task(task_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    if task.status != TaskStatus.CREATED:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Task is in {task.status.value} state. "
                "Only CREATED tasks can be started."
            ),
        )
    try:
        await transition_task(db, task, TaskStatus.IN_PROGRESS)
        await emit_agent_event(
            db,
            task_id,
            "TASK_STARTED",
            f"Task started by worker {task.worker_id}",
            input_params={"worker_id": task.worker_id},
        )
        await db.commit()
    except InvalidTransitionError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return {"task_id": task_id, "status": task.status.value}


@router.get("/tasks/{task_id}/checklist", response_model=List[ChecklistItemResponse])
async def get_checklist(task_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ChecklistItem)
        .where(ChecklistItem.task_id == task_id)
        .order_by(ChecklistItem.order_index)
    )
    items = result.scalars().all()
    return items
