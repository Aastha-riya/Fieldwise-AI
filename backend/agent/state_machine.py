"""Task state machine for FIELDWISE AI."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.task import Task, TaskStatus

logger = logging.getLogger(__name__)


class InvalidTransitionError(Exception):
    def __init__(self, current_state: str, requested_state: str):
        super().__init__(
            f"Cannot transition from {current_state} to {requested_state}"
        )
        self.current_state = current_state
        self.requested_state = requested_state


# Valid state transitions
VALID_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.CREATED: {TaskStatus.IN_PROGRESS},
    TaskStatus.IN_PROGRESS: {
        TaskStatus.NEEDS_EVIDENCE,
        TaskStatus.NEEDS_CLARIFICATION,
        TaskStatus.READY_FOR_REVIEW,
        TaskStatus.ESCALATED,
    },
    TaskStatus.NEEDS_EVIDENCE: {
        TaskStatus.IN_PROGRESS,
        TaskStatus.NEEDS_CLARIFICATION,
        TaskStatus.READY_FOR_REVIEW,
        TaskStatus.ESCALATED,
    },
    TaskStatus.NEEDS_CLARIFICATION: {
        TaskStatus.IN_PROGRESS,
        TaskStatus.NEEDS_EVIDENCE,
        TaskStatus.READY_FOR_REVIEW,
        TaskStatus.ESCALATED,
    },
    TaskStatus.READY_FOR_REVIEW: {
        TaskStatus.COMPLETED,
        TaskStatus.ESCALATED,
        TaskStatus.NEEDS_EVIDENCE,
        TaskStatus.NEEDS_CLARIFICATION,
    },
    TaskStatus.COMPLETED: set(),
    TaskStatus.ESCALATED: {TaskStatus.IN_PROGRESS, TaskStatus.READY_FOR_REVIEW},
}


async def transition_task(
    db: AsyncSession, task: Task, new_status: TaskStatus
) -> Task:
    """Transition *task* to *new_status* if the transition is allowed.

    For the COMPLETED transition the function additionally verifies that:
    - every mandatory ChecklistItem has at least one PASS ValidationResult, and
    - there are no unresolved Contradictions.

    Raises InvalidTransitionError for any disallowed or blocked transition.
    """
    allowed = VALID_TRANSITIONS.get(task.status, set())
    if new_status not in allowed:
        raise InvalidTransitionError(task.status.value, new_status.value)

    if new_status == TaskStatus.COMPLETED:
        # Import here to avoid circular imports
        from backend.models.validation import ValidationResult, ValidationStatus
        from backend.models.validation import Contradiction
        from backend.models.task import ChecklistItem

        # Check all mandatory items have at least one PASS ValidationResult
        mand_result = await db.execute(
            select(ChecklistItem).where(
                ChecklistItem.task_id == task.id,
                ChecklistItem.mandatory.is_(True),
            )
        )
        mandatory_items = mand_result.scalars().all()

        blocking: list[str] = []
        for item in mandatory_items:
            vr_result = await db.execute(
                select(ValidationResult).where(
                    ValidationResult.task_id == task.id,
                    ValidationResult.checklist_item_id == item.id,
                    ValidationResult.status == ValidationStatus.PASS,
                )
            )
            if not vr_result.scalars().first():
                blocking.append(item.item_key)

        # Check no unresolved contradictions
        contr_result = await db.execute(
            select(Contradiction).where(
                Contradiction.task_id == task.id,
                Contradiction.resolved.is_(False),
            )
        )
        open_contradictions = contr_result.scalars().all()

        if blocking or open_contradictions:
            items_str = ", ".join(blocking)
            contr_str = (
                f"{len(open_contradictions)} unresolved contradiction(s)"
                if open_contradictions
                else ""
            )
            details = " | ".join(filter(None, [items_str, contr_str]))
            raise InvalidTransitionError(
                task.status.value,
                new_status.value,
            )

    task.status = new_status
    db.add(task)
    await db.flush()
    logger.info("Task %d transitioned to %s", task.id, new_status.value)
    return task
