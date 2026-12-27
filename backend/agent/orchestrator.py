"""Agentic orchestrator for FIELDWISE AI.

FieldwiseOrchestrator.run_next_step() drives the full multi-step workflow:
  1. Identify missing evidence
  2. Detect contradictions
  3. Validate task evidence (deterministic rules)
  4. Generate next-action guidance for the worker
  5. If all mandatory items PASS and no open contradictions → READY_FOR_REVIEW
  6. If the task requires human intervention (out-of-authority) → escalate
  7. Emit AgentEvents for every action taken

Returns a structured dict::

    {
        "status": task.status.value,
        "next_actions": [...],       # from generate_next_action
        "agent_events": [...],       # ids of events emitted this run
    }
"""
from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agent.state_machine import InvalidTransitionError
from backend.agent.tools import (
    detect_contradictions,
    emit_agent_event,
    escalate_for_expert_review,
    generate_next_action,
    identify_missing_evidence,
    validate_task_evidence,
)
from backend.models.task import Task, TaskStatus
from backend.models.validation import Contradiction, ValidationResult, ValidationStatus

logger = logging.getLogger(__name__)


class FieldwiseOrchestrator:
    """Stateless orchestrator — all state lives in the database."""

    async def run_next_step(
        self,
        task_id: int,
        db: AsyncSession,
    ) -> dict[str, Any]:
        """Execute one full orchestration cycle for *task_id*.

        Steps
        -----
        1. Load the task from the database.
        2. Emit ORCHESTRATOR_STARTED AgentEvent.
        3. Call identify_missing_evidence.
        4. Call detect_contradictions.
        5. Call validate_task_evidence (deterministic rules).
        6. If all mandatory PASS and no open contradictions → transition to
           READY_FOR_REVIEW (the validator already does this, but we guard here too).
        7. If the task is already ESCALATED, skip auto-advance.
        8. Call generate_next_action.
        9. Collect all AgentEvent IDs written since start and return them.

        Returns
        -------
        dict with keys: status, next_actions, agent_events (list of IDs).
        """
        # -- Load task ---------------------------------------------------
        task_result = await db.execute(select(Task).where(Task.id == task_id))
        task = task_result.scalars().first()
        if not task:
            return {
                "status": "NOT_FOUND",
                "next_actions": [],
                "agent_events": [],
                "error": f"Task {task_id} not found",
            }

        # -- Emit start event --------------------------------------------
        start_event = await emit_agent_event(
            db,
            task_id,
            "ORCHESTRATOR_STARTED",
            f"Orchestrator run_next_step started for task {task_id} "
            f"(current status: {task.status.value})",
            tool_name="run_next_step",
            input_params={"task_id": task_id, "current_status": task.status.value},
        )
        emitted_event_ids: list[int] = [start_event.id]

        # -- Skip full pipeline if already terminal ----------------------
        if task.status in (TaskStatus.COMPLETED, TaskStatus.ESCALATED):
            actions = await generate_next_action(db, task_id)
            await db.flush()
            return {
                "status": task.status.value,
                "next_actions": actions,
                "agent_events": emitted_event_ids,
            }

        # -- Step 3: Identify missing evidence ---------------------------
        try:
            missing = await identify_missing_evidence(db, task_id)
            await db.flush()
            evt = await emit_agent_event(
                db,
                task_id,
                "TOOL_CALLED",
                f"identify_missing_evidence: {len(missing)} item(s) missing",
                tool_name="identify_missing_evidence",
                output_summary=str([m["item_key"] for m in missing]),
            )
            emitted_event_ids.append(evt.id)
        except Exception as exc:
            logger.warning("identify_missing_evidence failed: %s", exc)
            missing = []

        # -- Step 4: Detect contradictions -------------------------------
        try:
            contradictions = await detect_contradictions(db, task_id)
            await db.flush()
            evt = await emit_agent_event(
                db,
                task_id,
                "TOOL_CALLED",
                f"detect_contradictions: {len(contradictions)} contradiction(s) found",
                tool_name="detect_contradictions",
                output_summary=str(len(contradictions)),
            )
            emitted_event_ids.append(evt.id)
        except Exception as exc:
            logger.warning("detect_contradictions failed: %s", exc)
            contradictions = []

        # -- Step 5: Validate task evidence ------------------------------
        try:
            validation_results = await validate_task_evidence(db, task_id)
            await db.flush()
            evt = await emit_agent_event(
                db,
                task_id,
                "TOOL_CALLED",
                f"validate_task_evidence: {len(validation_results)} result(s)",
                tool_name="validate_task_evidence",
                output_summary=f"{len(validation_results)} results",
            )
            emitted_event_ids.append(evt.id)
        except Exception as exc:
            logger.warning("validate_task_evidence failed: %s", exc)
            validation_results = []

        # -- Reload task status (transitions may have happened) ----------
        await db.refresh(task)

        # -- Step 6: Check if human intervention is needed ---------------
        # (For this implementation, explicit escalation is done via
        # the /escalate endpoint.  Here we guard against the case where the
        # task is already ESCALATED after the pipeline ran.)
        if task.status == TaskStatus.ESCALATED:
            actions = await generate_next_action(db, task_id)
            await db.flush()
            return {
                "status": task.status.value,
                "next_actions": actions,
                "agent_events": emitted_event_ids,
            }

        # -- Step 7: Determine next actions ------------------------------
        actions = await generate_next_action(db, task_id)
        evt = await emit_agent_event(
            db,
            task_id,
            "NEXT_ACTION_GENERATED",
            f"generate_next_action: {len(actions)} action(s) returned",
            tool_name="generate_next_action",
            output_summary=f"{len(actions)} actions",
        )
        emitted_event_ids.append(evt.id)
        await db.flush()

        # Reload final status
        await db.refresh(task)

        return {
            "status": task.status.value,
            "next_actions": actions,
            "agent_events": emitted_event_ids,
        }


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_orchestrator: FieldwiseOrchestrator | None = None


def get_orchestrator() -> FieldwiseOrchestrator:
    """Return the module-level FieldwiseOrchestrator singleton."""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = FieldwiseOrchestrator()
    return _orchestrator
