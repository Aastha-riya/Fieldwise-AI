"""Demo Scenario: Poor audio / language switching — Req 15.2."""
from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.agent import AgentEvent
from backend.models.evidence import (
    EvidenceRecord,
    EvidenceSourceType,
    EvidenceVerificationStatus,
    Observation,
    ObservationSource,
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
    """Seed a task in IN_PROGRESS with Hindi/code-mixed voice input and UNVERIFIED evidence."""

    # 1. Task
    task = Task(
        title="Demo: Poor Audio / Language Switching",
        worker_id="worker_demo_02",
        task_pack_id="inbound_inspection",
        status=TaskStatus.IN_PROGRESS,
    )
    db.add(task)
    await db.flush()

    # 2. Checklist items — observed_package_count and condition_observation UNVERIFIED, rest PENDING
    items: dict[str, ChecklistItem] = {}
    unverified_keys = {"observed_package_count", "condition_observation"}
    for spec in _CHECKLIST_ITEMS:
        if spec["item_key"] in unverified_keys:
            status = ChecklistItemStatus.UNVERIFIED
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

    # 3. EvidenceRecords — 2 low-confidence UNVERIFIED voice records
    er_obs_count = EvidenceRecord(
        task_id=task.id,
        checklist_item_id=items["observed_package_count"].id,
        source_type=EvidenceSourceType.VOICE,
        original_ref="voice_transcript_ref_001",
        extracted_value="pachees packages mile hain",
        confidence=0.45,
        verification_status=EvidenceVerificationStatus.UNVERIFIED,
        quality_status=None,
    )
    db.add(er_obs_count)

    er_cond_obs = EvidenceRecord(
        task_id=task.id,
        checklist_item_id=items["condition_observation"].id,
        source_type=EvidenceSourceType.VOICE,
        original_ref="voice_transcript_ref_002",
        extracted_value="सभी पैकेज ठीक हैं, koi damage nahi",
        confidence=0.42,
        verification_status=EvidenceVerificationStatus.UNVERIFIED,
        quality_status=None,
    )
    db.add(er_cond_obs)
    await db.flush()

    # 4. Observations — 2, both Hindi/code-mixed with edited translations
    obs1 = Observation(
        task_id=task.id,
        checklist_item_id=items["observed_package_count"].id,
        original_transcript="pachees packages mile hain",
        edited_text="25 packages received",
        language="hi-IN",
        source=ObservationSource.VOICE,
    )
    db.add(obs1)

    obs2 = Observation(
        task_id=task.id,
        checklist_item_id=items["condition_observation"].id,
        original_transcript="सभी पैकेज ठीक हैं, koi damage nahi",
        edited_text="All packages are fine, no damage",
        language="hi-IN",
        source=ObservationSource.VOICE,
    )
    db.add(obs2)

    # 5. AgentEvents
    db.add(AgentEvent(
        task_id=task.id,
        event_type="TASK_STARTED",
        tool_name=None,
        description="Task started by worker_demo_02",
    ))
    db.add(AgentEvent(
        task_id=task.id,
        event_type="TOOL_CALLED",
        tool_name="record_worker_observation",
        description=(
            "Hindi/code-mixed voice observation recorded with low confidence "
            "(0.45 and 0.42) — manual correction may be required"
        ),
    ))
    await db.flush()

    return {
        "task_id": task.id,
        "scenario": "poor_audio",
        "message": (
            "Poor audio scenario loaded: task IN_PROGRESS, 2 UNVERIFIED voice "
            "EvidenceRecords with Hindi/code-mixed input, 2 Observations with edited translations."
        ),
    }
