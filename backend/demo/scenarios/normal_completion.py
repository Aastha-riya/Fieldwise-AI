"""Demo Scenario: Normal completion — Req 15.1."""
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
from backend.models.validation import DeterminedBy, ValidationResult, ValidationStatus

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
    """Seed a task in READY_FOR_REVIEW with all evidence VERIFIED and all ValidationResults PASS."""

    # 1. Task
    task = Task(
        title="Demo: Normal Inbound Inspection (Completed)",
        worker_id="worker_demo_01",
        task_pack_id="inbound_inspection",
        status=TaskStatus.READY_FOR_REVIEW,
    )
    db.add(task)
    await db.flush()

    # 2. Checklist items — all 8, all PASS
    items: dict[str, ChecklistItem] = {}
    for spec in _CHECKLIST_ITEMS:
        ci = ChecklistItem(
            task_id=task.id,
            item_key=spec["item_key"],
            label=spec["label"],
            description=spec["description"],
            mandatory=spec["mandatory"],
            evidence_type=spec["evidence_type"],
            order_index=spec["order_index"],
            status=ChecklistItemStatus.PASS,
        )
        db.add(ci)
        items[spec["item_key"]] = ci
    await db.flush()

    # 3. Evidence records — 7 mandatory items, all VERIFIED, confidence=0.95
    evidence_specs = [
        {
            "key": "shipment_reference",
            "source": EvidenceSourceType.DOCUMENT,
            "original_ref": "demo_delivery_note.pdf",
            "extracted_value": "SHP-2024-00123",
            "quality_status": None,
        },
        {
            "key": "expected_package_count",
            "source": EvidenceSourceType.DOCUMENT,
            "original_ref": "demo_delivery_note.pdf",
            "extracted_value": "25",
            "quality_status": None,
        },
        {
            "key": "observed_package_count",
            "source": EvidenceSourceType.VOICE,
            "original_ref": "voice_transcript_ref_001",
            "extracted_value": "25",
            "quality_status": None,
        },
        {
            "key": "label_photograph",
            "source": EvidenceSourceType.IMAGE,
            "original_ref": "demo_label_photo.jpg",
            "extracted_value": "Label clearly visible, tracking TRK-9988",
            "quality_status": "ACCEPTABLE",
        },
        {
            "key": "condition_photograph",
            "source": EvidenceSourceType.IMAGE,
            "original_ref": "demo_condition_photo.jpg",
            "extracted_value": "All packages undamaged",
            "quality_status": "ACCEPTABLE",
        },
        {
            "key": "condition_observation",
            "source": EvidenceSourceType.VOICE,
            "original_ref": "voice_transcript_ref_002",
            "extracted_value": "All packages in good condition, no visible damage",
            "quality_status": None,
        },
        {
            "key": "delivery_document",
            "source": EvidenceSourceType.DOCUMENT,
            "original_ref": "demo_delivery_note.pdf",
            "extracted_value": "Delivery note DN-2024-00123 signed",
            "quality_status": None,
        },
    ]

    for es in evidence_specs:
        er = EvidenceRecord(
            task_id=task.id,
            checklist_item_id=items[es["key"]].id,
            source_type=es["source"],
            original_ref=es["original_ref"],
            extracted_value=es["extracted_value"],
            confidence=0.95,
            verification_status=EvidenceVerificationStatus.VERIFIED,
            quality_status=es["quality_status"],
        )
        db.add(er)
    await db.flush()

    # 4. Observation for condition_observation
    obs = Observation(
        task_id=task.id,
        checklist_item_id=items["condition_observation"].id,
        original_transcript="All packages in good condition, no visible damage",
        language="en-US",
        source=ObservationSource.VOICE,
    )
    db.add(obs)

    # 5. ValidationResults — 7 mandatory items, all PASS, DETERMINISTIC
    validation_specs = [
        ("shipment_reference", "rule_shipment_ref_present"),
        ("expected_package_count", "rule_expected_count_present"),
        ("observed_package_count", "rule_count_match"),
        ("label_photograph", "rule_label_photo_present"),
        ("condition_photograph", "rule_condition_photo_present"),
        ("condition_observation", "rule_condition_obs_present"),
        ("delivery_document", "rule_delivery_doc_present"),
    ]
    for key, rule_id in validation_specs:
        vr = ValidationResult(
            task_id=task.id,
            checklist_item_id=items[key].id,
            status=ValidationStatus.PASS,
            rule_id=rule_id,
            reason="Evidence present and verified",
            determined_by=DeterminedBy.DETERMINISTIC,
        )
        db.add(vr)

    # 6. AgentEvents — TASK_STARTED, TOOL_CALLED, STATE_TRANSITION
    db.add(AgentEvent(
        task_id=task.id,
        event_type="TASK_STARTED",
        tool_name=None,
        description="Task started by worker_demo_01",
    ))
    db.add(AgentEvent(
        task_id=task.id,
        event_type="TOOL_CALLED",
        tool_name="validate_task_evidence",
        description="Validation executed — all mandatory checklist items PASS",
    ))
    db.add(AgentEvent(
        task_id=task.id,
        event_type="STATE_TRANSITION",
        tool_name=None,
        description="Task transitioned to READY_FOR_REVIEW",
    ))
    await db.flush()

    return {
        "task_id": task.id,
        "scenario": "normal_completion",
        "message": (
            "Normal completion scenario loaded: task READY_FOR_REVIEW, "
            "7 EvidenceRecords VERIFIED, 7 ValidationResults PASS."
        ),
    }
