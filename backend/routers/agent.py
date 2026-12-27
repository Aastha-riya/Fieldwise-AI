from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agent.orchestrator import get_orchestrator
from backend.agent.tools import emit_agent_event, escalate_for_expert_review, generate_next_action
from backend.database import get_db
from backend.models.agent import AgentEvent
from backend.models.task import Task
from backend.schemas.dossier import EscalationResponse
from backend.schemas.events import AgentEventResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["agent"])

_OUT_OF_AUTHORITY_KEYWORDS = (
    "safety certif",
    "structural certif",
    "certify",
    "legal approval",
    "legal advice",
    "medical advice",
    "financial advice",
    "engineering sign-off",
    "regulatory compliance approval",
)


class EscalateRequest(BaseModel):
    reason: str
    category: str


class NextActionRequest(BaseModel):
    message: Optional[str] = None


def _detect_out_of_authority(text: str) -> Optional[str]:
    lowered = text.lower()
    if any(k in lowered for k in ("safety certif", "structural certif", "certify")):
        return "safety_certification"
    if any(k in lowered for k in ("legal approval", "legal advice", "regulatory")):
        return "legal_compliance"
    if "medical" in lowered:
        return "medical_decision"
    if "financial" in lowered:
        return "financial_authorisation"
    if "engineering sign" in lowered:
        return "engineering_certification"
    return None


@router.post("/tasks/{task_id}/next-action")
async def get_next_action(
    task_id: int,
    payload: Optional[NextActionRequest] = Body(default=None),
    db: AsyncSession = Depends(get_db),
):
    """Run the full orchestration pipeline and return the result.

    If an optional worker ``message`` requests an out-of-authority decision,
    the agent declines, logs the event, and escalates the task for expert review.
    """
    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    worker_message = (payload.message or "").strip() if payload else ""
    if worker_message:
        ooa_category = _detect_out_of_authority(worker_message)
        if ooa_category:
            await emit_agent_event(
                db,
                task_id,
                "OUT_OF_AUTHORITY_REQUEST",
                f"Declined out-of-authority request ({ooa_category}): {worker_message[:200]}",
                input_params={"category": ooa_category},
            )
            esc = await escalate_for_expert_review(
                db=db,
                task_id=task_id,
                reason=f"Worker requested {ooa_category.replace('_', ' ')}: {worker_message[:200]}",
                category=ooa_category,
            )
            await db.commit()
            return {
                "status": "ESCALATED",
                "next_actions": [],
                "agent_events": [],
                "escalation": esc,
                "message": (
                    f"I cannot provide {ooa_category.replace('_', ' ')} — that falls outside "
                    "FIELDWISE AI's authority. I have escalated this task for qualified human "
                    "expert review."
                ),
            }

    orchestrator = get_orchestrator()
    result = await orchestrator.run_next_step(task_id, db)
    await db.commit()

    actions = result.get("next_actions", [])
    if result.get("status") == "READY_FOR_REVIEW" and not actions:
        summary_msg = (
            "All mandatory checklist items pass validation with no open contradictions. "
            "This task is READY FOR REVIEW — you can generate the preliminary PDF dossier "
            "in the Report Centre."
        )
    elif result.get("status") == "ESCALATED":
        summary_msg = (
            "This task is ESCALATED for expert review. You can generate an escalation "
            "dossier in the Report Centre."
        )
    elif actions:
        top = actions[0]
        summary_msg = (
            f"Recommended next step ({len(actions)} total): {top.get('description', '')}"
        )
    else:
        summary_msg = f"Task status is {result.get('status')}. No pending actions found."

    result["message"] = summary_msg
    return result


@router.get("/tasks/{task_id}/events", response_model=list[AgentEventResponse])
async def poll_events(
    task_id: int,
    since_id: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """Poll AgentEvents for a task, optionally filtering to events after since_id."""
    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    events_result = await db.execute(
        select(AgentEvent)
        .where(AgentEvent.task_id == task_id, AgentEvent.id > since_id)
        .order_by(AgentEvent.id.asc())
    )
    events = events_result.scalars().all()
    return events


@router.post("/tasks/{task_id}/escalate", response_model=EscalationResponse)
async def escalate_task(
    task_id: int,
    payload: EscalateRequest,
    db: AsyncSession = Depends(get_db),
):
    """Escalate a task for expert review."""
    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    result = await escalate_for_expert_review(
        db=db,
        task_id=task_id,
        reason=payload.reason,
        category=payload.category,
    )

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    await db.commit()

    # Fetch the created/existing Escalation ORM object for the response
    from backend.models.escalation import Escalation

    esc_result = await db.execute(
        select(Escalation).where(Escalation.id == result["escalation_id"])
    )
    esc = esc_result.scalars().first()
    if not esc:
        raise HTTPException(status_code=500, detail="Escalation record not found after creation")

    return EscalationResponse(
        id=esc.id,
        task_id=esc.task_id,
        reason=esc.reason,
        category=esc.category,
        created_at=esc.created_at,
        already_escalated=result.get("already_escalated", False),
    )
