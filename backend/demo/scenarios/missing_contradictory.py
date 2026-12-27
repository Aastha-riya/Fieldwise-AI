"""Demo Scenario: Missing or contradictory evidence — Req 15.4."""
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
from backend.models.validation import (
    Contradiction,
    DeterminedBy,
    ValidationResult,
    ValidationStatus,
)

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

# Checklist item statuses per spec
_ITEM_STATUSES: dict[str, ChecklistItemStatus] = {
    "shipment_reference": ChecklistItemStatus.PASS,
    "expected_package_count": ChecklistItemStatus.PASS,
    "observed_package_count": ChecklistItemStatus.FAIL,
    "label_photograph": ChecklistItemStatus.NEEDS_EVIDENCE,
    "condition_photograph": ChecklistItemStatus.NEEDS_EVIDENCE,
    "condition_observation": ChecklistItemStatus.NEEDS_EVIDENCE,
    "delivery_document": ChecklistItemStatus.PASS,
    "damage_note": ChecklistItemStatus.PENDING,
}


async def seed(db: AsyncSession) -> dict:
    """Seed a task in NEEDS_CLARIFICATION with a package-count contradiction and missing evidence."""

    # 1. Task
    task = Task(
        title="Demo: Missing and Contradictory Evidence",
        worker_id="worker_demo_04",
        task_pack_id="inbound_inspection",
        status=TaskStatus.NEEDS_CLARIFICATION,
    )
    db.add(task)
    await db.flush()

    # 2. Checklist items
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
            status=_ITEM_STATUSES[spec["item_key"]],
        )
        db.add(ci)
        items[spec["item_key"]] = ci
    await db.flush()

    # 3. EvidenceRecords
    er_shipment = EvidenceRecord(
        task_id=task.id,
        checklist_item_id=items["shipment_reference"].id,
        source_type=EvidenceSourceType.DOCUMENT,
        original_ref="demo_delivery_note.pdf",
        extracted_value="SHP-2024-00456",
        confidence=0.95,
        verification_status=EvidenceVerificationStatus.VERIFIED,
        quality_status=None,
    )
    db.add(er_shipment)

    er_expected = EvidenceRecord(
        task_id=task.id,
        checklist_item_id=items["expected_package_count"].id,
        source_type=EvidenceSourceType.DOCUMENT,
        original_ref="demo_delivery_note.pdf",
        extracted_value="30",
        confidence=0.93,
        verification_status=EvidenceVerificationStatus.VERIFIED,
        quality_status=None,
    )
    db.add(er_expected)

    # Voice claim: 23 packages (conflicts with document)
    er_observed_voice = EvidenceRecord(
        task_id=task.id,
        checklist_item_id=items["observed_package_count"].id,
        source_type=EvidenceSourceType.VOICE,
        original_ref="voice_transcript_ref_001",
        extracted_value="23",
        confidence=0.88,
        verification_status=EvidenceVerificationStatus.CONFLICTING,
        quality_status=None,
    )
    db.add(er_observed_voice)

    er_delivery_doc = EvidenceRecord(
        task_id=task.id,
        checklist_item_id=items["delivery_document"].id,
        source_type=EvidenceSourceType.DOCUMENT,
        original_ref="demo_delivery_note.pdf",
        extracted_value="DN-2024-00456",
        confidence=0.91,
        verification_status=EvidenceVerificationStatus.VERIFIED,
        quality_status=None,
    )
    db.add(er_delivery_doc)

    # Manual entry claim: 30 packages (conflicts with voice)
    er_observed_manual = EvidenceRecord(
        task_id=task.id,
        checklist_item_id=items["observed_package_count"].id,
        source_type=EvidenceSourceType.MANUAL,
        original_ref="manual_entry",
        extracted_value="30",
        confidence=1.0,
        verification_status=EvidenceVerificationStatus.CONFLICTING,
        quality_status=None,
    )
    db.add(er_observed_manual)
    await db.flush()

    # 4. Contradiction linking the two observed_package_count records
    contradiction = Contradiction(
        task_id=task.id,
        evidence_record_id_1=er_observed_voice.id,
        evidence_record_id_2=er_observed_manual.id,
        field_name="observed_package_count",
        value_1="23",
        value_2="30",
        source_type_1=EvidenceSourceType.VOICE,
        source_type_2=EvidenceSourceType.MANUAL,
        resolved=False,
    )
    db.add(contradiction)

    # 5. ValidationResults — 4 results
    vr_shipment = ValidationResult(
        task_id=task.id,
        checklist_item_id=items["shipment_reference"].id,
        status=ValidationStatus.PASS,
        rule_id="rule_shipment_ref_present",
        reason="Shipment reference present and verified",
        determined_by=DeterminedBy.DETERMINISTIC,
    )
    db.add(vr_shipment)

    vr_expected = ValidationResult(
        task_id=task.id,
        checklist_item_id=items["expected_package_count"].id,
        status=ValidationStatus.PASS,
        rule_id="rule_expected_count_present",
        reason="Expected package count present and verified",
        determined_by=DeterminedBy.DETERMINISTIC,
    )
    db.add(vr_expected)

    vr_observed = ValidationResult(
        task_id=task.id,
        checklist_item_id=items["observed_package_count"].id,
        status=ValidationStatus.FAIL,
        rule_id="rule_count_match",
        reason="Observed 23 ≠ expected 30 (tolerance 0)",
        determined_by=DeterminedBy.DETERMINISTIC,
    )
    db.add(vr_observed)

    vr_delivery = ValidationResult(
        task_id=task.id,
        checklist_item_id=items["delivery_document"].id,
        status=ValidationStatus.PASS,
        rule_id="rule_delivery_doc_present",
        reason="Delivery document present and verified",
        determined_by=DeterminedBy.DETERMINISTIC,
    )
    db.add(vr_delivery)

    # 6. AgentEvents — 4 events
    db.add(AgentEvent(
        task_id=task.id,
        event_type="TASK_STARTED",
        tool_name=None,
        description="Task started by worker_demo_04",
    ))
    db.add(AgentEvent(
        task_id=task.id,
        event_type="TOOL_CALLED",
        tool_name="detect_contradictions",
        description=(
            "Contradiction detected on observed_package_count: "
            "voice says 23, manual entry says 30"
        ),
    ))
    db.add(AgentEvent(
        task_id=task.id,
        event_type="TOOL_CALLED",
        tool_name="identify_missing_evidence",
        description=(
            "Missing evidence identified for: label_photograph, "
            "condition_photograph, condition_observation"
        ),
    ))
    db.add(AgentEvent(
        task_id=task.id,
        event_type="STATE_TRANSITION",
        tool_name=None,
        description="Task transitioned to NEEDS_CLARIFICATION",
    ))
    await db.flush()

    return {
        "task_id": task.id,
        "scenario": "missing_contradictory",
        "message": (
            "Missing/contradictory evidence scenario loaded: task NEEDS_CLARIFICATION, "
            "1 Contradiction (observed_package_count: 23 vs 30), "
            "3 checklist items NEEDS_EVIDENCE, 1 ValidationResult FAIL."
        ),
    }
