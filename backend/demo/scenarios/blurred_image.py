"""Demo Scenario: Blurred image — Req 15.3."""
from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.agent import AgentEvent
from backend.models.evidence import (
    EvidenceRecord,
    EvidenceSourceType,
    EvidenceVerificationStatus,
)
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
    """Seed a task in NEEDS_EVIDENCE state due to blurred label and condition photographs."""

    # 1. Task
    task = Task(
        title="Demo: Blurred Image — Retake Required",
        worker_id="worker_demo_03",
        task_pack_id="inbound_inspection",
        status=TaskStatus.NEEDS_EVIDENCE,
    )
    db.add(task)
    await db.flush()

    # 2. Checklist items — label_photograph and condition_photograph NEEDS_EVIDENCE, rest PENDING
    items: dict[str, ChecklistItem] = {}
    needs_evidence_keys = {"label_photograph", "condition_photograph"}
    for spec in _CHECKLIST_ITEMS:
        if spec["item_key"] in needs_evidence_keys:
            status = ChecklistItemStatus.NEEDS_EVIDENCE
        else:
            status = ChecklistItemStatus.PENDING
        ci = ChecklistItem(
            task_id=task.id,
            item_key=spec["item_key"],
            label=spec["label"],
            description=spec["description"],
            mandatory=spec["mandatory"],
            evidence_type=spec["evidence_type"],
            order_index=spec["order_index"],
            status=status,
        )
        db.add(ci)
        items[spec["item_key"]] = ci
    await db.flush()

    # 3. EvidenceRecords — 2 blurred images, confidence=0.0, UNVERIFIED, quality_status=BLURRED
    er_label = EvidenceRecord(
        task_id=task.id,
        checklist_item_id=items["label_photograph"].id,
        source_type=EvidenceSourceType.IMAGE,
        original_ref="demo_label_photo.jpg",
        extracted_value=None,
        confidence=0.0,
        verification_status=EvidenceVerificationStatus.UNVERIFIED,
        quality_status="BLURRED",
    )
    db.add(er_label)

    er_condition = EvidenceRecord(
        task_id=task.id,
        checklist_item_id=items["condition_photograph"].id,
        source_type=EvidenceSourceType.IMAGE,
        original_ref="demo_condition_photo.jpg",
        extracted_value=None,
        confidence=0.0,
        verification_status=EvidenceVerificationStatus.UNVERIFIED,
        quality_status="BLURRED",
    )
    db.add(er_condition)

    # 4. AgentEvents — TASK_STARTED, TOOL_CALLED(analyse_uploaded_image), STATE_TRANSITION
    db.add(AgentEvent(
        task_id=task.id,
        event_type="TASK_STARTED",
        tool_name=None,
        description="Task started by worker_demo_03",
    ))
    db.add(AgentEvent(
        task_id=task.id,
        event_type="TOOL_CALLED",
        tool_name="analyse_uploaded_image",
        description=(
            "Blur detected on label_photograph and condition_photograph "
            "(quality_status=BLURRED, confidence=0.0) — worker prompted to retake"
        ),
    ))
    db.add(AgentEvent(
        task_id=task.id,
        event_type="STATE_TRANSITION",
        tool_name=None,
        description="Task transitioned to NEEDS_EVIDENCE due to blurred photographs",
    ))
    await db.flush()

    return {
        "task_id": task.id,
        "scenario": "blurred_image",
        "message": (
            "Blurred image scenario loaded: task NEEDS_EVIDENCE, "
            "2 blurred EvidenceRecords (label_photograph, condition_photograph)."
        ),
    }
