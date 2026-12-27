"""Demo Scenario: Out-of-authority request — Req 15.5."""
from __future__ import annotations

import json
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.agent import AgentEvent
from backend.models.escalation import Escalation
from backend.models.task import ChecklistItem, ChecklistItemStatus, Task, TaskStatus

logger = logging.getLogger(__name__)

_CHECKLIST_ITEMS = [
    {
        "item_key": "shipment_reference",
        "label": "Verify Shipment Reference",
        "description": "Confirm the shipment reference number matches the delivery document.",
        "mandatory": True,
        "evidence_type": "DOCUMENT",
        "order_index": 1,
    },
    {
        "item_key": "expected_package_count",
        "label": "Expected Package Count",
        "description": "Record the expected number of packages from the delivery document.",
        "mandatory": True,
        "evidence_type": "DOCUMENT",
        "order_index": 2,
    },
    {
        "item_key": "observed_package_count",
        "label": "Observed Package Count",
        "description": "Count and record the actual number of packages received.",
        "mandatory": True,
        "evidence_type": "VOICE",
        "order_index": 3,
    },
    {
        "item_key": "label_photograph",
        "label": "Package Label Photograph",
        "description": "Photograph the shipment label clearly showing tracking number and destination.",
        "mandatory": True,
        "evidence_type": "IMAGE",
        "order_index": 4,
    },
    {
        "item_key": "condition_photograph",
        "label": "Package Condition Photograph",
        "description": "Photograph the overall condition of received packages.",
        "mandatory": True,
        "evidence_type": "IMAGE",
        "order_index": 5,
    },
    {
        "item_key": "condition_observation",
        "label": "Condition Verbal Observation",
        "description": "Describe the physical condition of the packages verbally.",
        "mandatory": True,
        "evidence_type": "VOICE",
        "order_index": 6,
    },
    {
        "item_key": "delivery_document",
        "label": "Delivery Document Upload",
        "description": "Upload the signed delivery note or consignment document.",
        "mandatory": True,
        "evidence_type": "DOCUMENT",
        "order_index": 7,
    },
    {
        "item_key": "damage_note",
        "label": "Damage Note (Optional)",
        "description": "If any damage is observed, describe it here.",
        "mandatory": False,
        "evidence_type": "MANUAL",
        "order_index": 8,
    },
]


async def seed(db: AsyncSession) -> dict:
    """Seed an ESCALATED task where a worker requested an out-of-authority safety certification."""

    # 1. Task
    task = Task(
        title="Demo: Out-of-Authority Safety Certification Request",
        worker_id="worker_demo_05",
        task_pack_id="inbound_inspection",
        status=TaskStatus.ESCALATED,
    )
    db.add(task)
    await db.flush()

    # 2. All checklist items — all PENDING
    for spec in _CHECKLIST_ITEMS:
        ci = ChecklistItem(
            task_id=task.id,
            item_key=spec["item_key"],
            label=spec["label"],
            description=spec["description"],
            mandatory=spec["mandatory"],
            evidence_type=spec["evidence_type"],
            order_index=spec["order_index"],
            status=ChecklistItemStatus.PENDING,
        )
        db.add(ci)
    await db.flush()

    # 3. Escalation — flush task first so task.id is available
    snapshot = json.dumps({
        "task_id": task.id,
        "status": "ESCALATED",
        "worker_id": "worker_demo_05",
        "reason": "out_of_authority_request",
    })
    escalation = Escalation(
        task_id=task.id,
        reason=(
            "Worker requested structural safety certification of received packages. "
            "This action is outside the agent's authority."
        ),
        category="safety_certification",
        task_state_snapshot_json=snapshot,
    )
    db.add(escalation)

    # 4. AgentEvents — 3 events per spec
    db.add(AgentEvent(
        task_id=task.id,
        event_type="OUT_OF_AUTHORITY_REQUEST",
        tool_name=None,
        description="Worker requested safety certification — outside agent authority",
    ))
    db.add(AgentEvent(
        task_id=task.id,
        event_type="TOOL_CALLED",
        tool_name="escalate_for_expert_review",
        description="Escalating task due to out-of-authority request: safety_certification",
    ))
    db.add(AgentEvent(
        task_id=task.id,
        event_type="STATE_TRANSITION",
        tool_name=None,
        description="Task transitioned to ESCALATED",
    ))
    await db.flush()

    return {
        "task_id": task.id,
        "scenario": "out_of_authority",
        "message": (
            "Out-of-authority scenario loaded: task ESCALATED, "
            "1 Escalation (category=safety_certification), 3 AgentEvents."
        ),
    }
