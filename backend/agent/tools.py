"""All 11 callable agent tools for FIELDWISE AI."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.agent import AgentEvent
from backend.models.task import Task, TaskStatus, ChecklistItem, ChecklistItemStatus
from backend.models.evidence import (
    EvidenceRecord,
    EvidenceSourceType,
    EvidenceVerificationStatus,
    Observation,
    ObservationSource,
)
from backend.models.validation import ValidationResult, ValidationStatus, Contradiction
from backend.models.escalation import Escalation
from backend.agent.state_machine import transition_task, InvalidTransitionError

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helper: emit agent event
# ---------------------------------------------------------------------------


async def emit_agent_event(
    db: AsyncSession,
    task_id: int,
    event_type: str,
    description: str,
    tool_name: Optional[str] = None,
    input_params: Optional[dict] = None,
    output_summary: Optional[str] = None,
) -> AgentEvent:
    """Create and flush an AgentEvent row."""
    event = AgentEvent(
        task_id=task_id,
        event_type=event_type,
        tool_name=tool_name,
        description=description,
        input_params_json=json.dumps(input_params) if input_params else None,
        output_summary=output_summary,
    )
    db.add(event)
    await db.flush()
    return event


# ---------------------------------------------------------------------------
# Tool 1: get_task_checklist
# ---------------------------------------------------------------------------


async def get_task_checklist(db: AsyncSession, task_id: int) -> list[dict]:
    """Return all ChecklistItems for a task, ordered by order_index."""
    result = await db.execute(
        select(ChecklistItem)
        .where(ChecklistItem.task_id == task_id)
        .order_by(ChecklistItem.order_index)
    )
    items = result.scalars().all()

    await emit_agent_event(
        db,
        task_id,
        "TOOL_CALLED",
        f"Retrieved checklist for task {task_id} ({len(items)} items)",
        tool_name="get_task_checklist",
        output_summary=f"{len(items)} items returned",
    )

    return [
        {
            "id": item.id,
            "item_key": item.item_key,
            "label": item.label,
            "description": item.description,
            "mandatory": item.mandatory,
            "evidence_type": item.evidence_type,
            "status": item.status.value,
            "order_index": item.order_index,
        }
        for item in items
    ]


# ---------------------------------------------------------------------------
# Tool 2: update_checklist_item
# ---------------------------------------------------------------------------


async def update_checklist_item(
    db: AsyncSession,
    task_id: int,
    item_key: str,
    new_status: ChecklistItemStatus,
) -> dict:
    """Update the status of a single ChecklistItem."""
    result = await db.execute(
        select(ChecklistItem).where(
            ChecklistItem.task_id == task_id,
            ChecklistItem.item_key == item_key,
        )
    )
    item = result.scalars().first()
    if not item:
        return {"error": f"ChecklistItem '{item_key}' not found for task {task_id}"}

    old_status = item.status
    item.status = new_status
    db.add(item)
    await db.flush()

    await emit_agent_event(
        db,
        task_id,
        "CHECKLIST_ITEM_UPDATED",
        f"ChecklistItem '{item_key}' updated from {old_status.value} to {new_status.value}",
        tool_name="update_checklist_item",
        input_params={"item_key": item_key, "new_status": new_status.value},
        output_summary=f"Status: {new_status.value}",
    )

    return {
        "item_key": item_key,
        "old_status": old_status.value,
        "new_status": new_status.value,
    }


# ---------------------------------------------------------------------------
# Tool 3: record_worker_observation
# ---------------------------------------------------------------------------


async def record_worker_observation(
    db: AsyncSession,
    task_id: int,
    original_transcript: str,
    language: str = "en-US",
    source: str = "VOICE",
    edited_text: Optional[str] = None,
    checklist_item_key: Optional[str] = None,
) -> dict:
    """Record a voice or manual observation and optionally create an EvidenceRecord."""
    checklist_item_id: Optional[int] = None
    if checklist_item_key:
        ci_result = await db.execute(
            select(ChecklistItem).where(
                ChecklistItem.task_id == task_id,
                ChecklistItem.item_key == checklist_item_key,
            )
        )
        ci = ci_result.scalars().first()
        if ci:
            checklist_item_id = ci.id

    obs = Observation(
        task_id=task_id,
        checklist_item_id=checklist_item_id,
        original_transcript=original_transcript,
        edited_text=edited_text,
        language=language,
        source=ObservationSource(source),
    )
    db.add(obs)
    await db.flush()

    # Create an EvidenceRecord only when linked to a checklist item
    if checklist_item_id is not None:
        effective_text = edited_text or original_transcript
        evidence = EvidenceRecord(
            task_id=task_id,
            checklist_item_id=checklist_item_id,
            source_type=EvidenceSourceType.VOICE,
            original_ref=f"transcript_{obs.id}",
            extracted_value=effective_text,
            confidence=0.8 if language.startswith("en") else 0.6,
            verification_status=EvidenceVerificationStatus.UNVERIFIED,
        )
        db.add(evidence)
        await db.flush()

    await emit_agent_event(
        db,
        task_id,
        "OBSERVATION_RECORDED",
        f"Observation recorded (language={language}, source={source})",
        tool_name="record_worker_observation",
        input_params={
            "checklist_item_key": checklist_item_key,
            "language": language,
            "source": source,
        },
        output_summary=f"Observation ID: {obs.id}",
    )

    return {
        "observation_id": obs.id,
        "original_transcript": obs.original_transcript,
        "edited_text": obs.edited_text,
        "language": obs.language,
        "source": obs.source.value,
        "checklist_item_id": checklist_item_id,
    }


# ---------------------------------------------------------------------------
# Tool 4: identify_missing_evidence
# ---------------------------------------------------------------------------


async def identify_missing_evidence(db: AsyncSession, task_id: int) -> list[dict]:
    """Return mandatory checklist items that have no satisfactory EvidenceRecord."""
    ci_result = await db.execute(
        select(ChecklistItem).where(
            ChecklistItem.task_id == task_id,
            ChecklistItem.mandatory.is_(True),
        )
    )
    mandatory_items = ci_result.scalars().all()

    missing: list[dict] = []
    for item in mandatory_items:
        er_result = await db.execute(
            select(EvidenceRecord).where(
                EvidenceRecord.task_id == task_id,
                EvidenceRecord.checklist_item_id == item.id,
                EvidenceRecord.verification_status
                != EvidenceVerificationStatus.MISSING,
            )
        )
        evidence = er_result.scalars().first()
        if not evidence:
            missing.append(
                {
                    "item_key": item.item_key,
                    "label": item.label,
                    "evidence_type": item.evidence_type,
                    "mandatory": True,
                }
            )

    await emit_agent_event(
        db,
        task_id,
        "MISSING_EVIDENCE_IDENTIFIED",
        f"Found {len(missing)} mandatory item(s) with no evidence",
        tool_name="identify_missing_evidence",
        output_summary=f"{len(missing)} missing: {[m['item_key'] for m in missing]}",
    )

    # Transition to NEEDS_EVIDENCE when gaps exist and transition is legal
    if missing:
        task_result = await db.execute(select(Task).where(Task.id == task_id))
        task = task_result.scalars().first()
        if task and task.status in (
            TaskStatus.IN_PROGRESS,
            TaskStatus.NEEDS_CLARIFICATION,
        ):
            try:
                await transition_task(db, task, TaskStatus.NEEDS_EVIDENCE)
            except InvalidTransitionError:
                pass  # Already in an appropriate state

    return missing


# ---------------------------------------------------------------------------
# Tool 5: detect_contradictions
# ---------------------------------------------------------------------------


async def detect_contradictions(db: AsyncSession, task_id: int) -> list[dict]:
    """Compare EvidenceRecord values per checklist item and record Contradictions."""
    from backend.taskpack.loader import get_task_pack

    ci_result = await db.execute(
        select(ChecklistItem).where(ChecklistItem.task_id == task_id)
    )
    checklist_items = ci_result.scalars().all()

    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()

    # Attempt to read tolerance from task pack
    tolerance: float = 0.0
    if task:
        try:
            pack = get_task_pack()
            for t in pack.get("tasks", []):
                if t["id"] == task.task_pack_id:
                    for rule in t.get("validation_rules", []):
                        if rule.get("type") == "NUMERIC_COMPARISON":
                            tolerance = float(rule.get("tolerance", 0))
                    break
        except Exception:
            pass

    contradictions_found: list[dict] = []

    for item in checklist_items:
        er_result = await db.execute(
            select(EvidenceRecord).where(
                EvidenceRecord.task_id == task_id,
                EvidenceRecord.checklist_item_id == item.id,
                EvidenceRecord.extracted_value.is_not(None),
            )
        )
        records = er_result.scalars().all()

        if len(records) < 2:
            continue

        for i in range(len(records)):
            for j in range(i + 1, len(records)):
                r1, r2 = records[i], records[j]
                if r1.extracted_value is None or r2.extracted_value is None:
                    continue

                conflict = False
                v1_str = r1.extracted_value
                v2_str = r2.extracted_value

                try:
                    v1f, v2f = float(v1_str), float(v2_str)
                    if abs(v1f - v2f) > tolerance:
                        conflict = True
                        v1_str, v2_str = str(v1f), str(v2f)
                except (ValueError, TypeError):
                    if v1_str.strip().lower() != v2_str.strip().lower():
                        conflict = True

                if conflict:
                    # Avoid creating duplicate unresolved contradictions for the same pair
                    existing_contr = await db.execute(
                        select(Contradiction).where(
                            Contradiction.task_id == task_id,
                            Contradiction.evidence_record_id_1 == r1.id,
                            Contradiction.evidence_record_id_2 == r2.id,
                            Contradiction.resolved.is_(False),
                        )
                    )
                    if existing_contr.scalars().first():
                        continue
                    contr = Contradiction(
                        task_id=task_id,
                        evidence_record_id_1=r1.id,
                        evidence_record_id_2=r2.id,
                        field_name=item.item_key,
                        value_1=v1_str,
                        value_2=v2_str,
                        source_type_1=r1.source_type,
                        source_type_2=r2.source_type,
                        resolved=False,
                    )
                    db.add(contr)
                    r1.verification_status = EvidenceVerificationStatus.CONFLICTING
                    r2.verification_status = EvidenceVerificationStatus.CONFLICTING
                    db.add(r1)
                    db.add(r2)
                    await db.flush()
                    contradictions_found.append(
                        {
                            "field_name": item.item_key,
                            "value_1": v1_str,
                            "source_type_1": r1.source_type.value,
                            "value_2": v2_str,
                            "source_type_2": r2.source_type.value,
                        }
                    )

    await emit_agent_event(
        db,
        task_id,
        "CONTRADICTIONS_DETECTED" if contradictions_found else "TOOL_CALLED",
        f"Detected {len(contradictions_found)} contradiction(s)",
        tool_name="detect_contradictions",
        output_summary=f"{len(contradictions_found)} contradiction(s) found",
    )

    # Transition to NEEDS_CLARIFICATION when contradictions exist
    if contradictions_found and task:
        try:
            await transition_task(db, task, TaskStatus.NEEDS_CLARIFICATION)
        except InvalidTransitionError:
            pass

    return contradictions_found


# ---------------------------------------------------------------------------
# Tool 6: escalate_for_expert_review
# ---------------------------------------------------------------------------


async def escalate_for_expert_review(
    db: AsyncSession,
    task_id: int,
    reason: str,
    category: str,
) -> dict:
    """Escalate a task for expert review; idempotent if already ESCALATED."""
    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        return {"error": f"Task {task_id} not found"}

    # Idempotency: return existing escalation if already escalated
    if task.status == TaskStatus.ESCALATED:
        existing = await db.execute(
            select(Escalation)
            .where(Escalation.task_id == task_id)
            .order_by(Escalation.created_at.desc())
        )
        esc = existing.scalars().first()
        if esc:
            return {
                "escalation_id": esc.id,
                "task_id": task_id,
                "reason": esc.reason,
                "category": esc.category,
                "already_escalated": True,
            }

    snapshot = {
        "task_id": task_id,
        "status": task.status.value,
        "task_pack_id": task.task_pack_id,
        "worker_id": task.worker_id,
    }

    escalation = Escalation(
        task_id=task_id,
        reason=reason,
        category=category,
        task_state_snapshot_json=json.dumps(snapshot),
    )
    db.add(escalation)
    await db.flush()

    await transition_task(db, task, TaskStatus.ESCALATED)

    await emit_agent_event(
        db,
        task_id,
        "TASK_ESCALATED",
        f"Task escalated: category={category}, reason={reason[:100]}",
        tool_name="escalate_for_expert_review",
        input_params={"reason": reason, "category": category},
        output_summary=f"Escalation ID: {escalation.id}",
    )

    return {
        "escalation_id": escalation.id,
        "task_id": task_id,
        "reason": reason,
        "category": category,
        "already_escalated": False,
    }


# ---------------------------------------------------------------------------
# Tool 7: generate_next_action
# ---------------------------------------------------------------------------


async def generate_next_action(db: AsyncSession, task_id: int) -> list[dict]:
    """Return a prioritised list of recommended next actions for a task."""
    actions: list[dict] = []
    priority = 1

    # Priority 1: checklist items with FAIL ValidationResults
    fail_result = await db.execute(
        select(ValidationResult).where(
            ValidationResult.task_id == task_id,
            ValidationResult.status == ValidationStatus.FAIL,
        )
    )
    fail_vrs = fail_result.scalars().all()
    for vr in fail_vrs:
        ci_result = await db.execute(
            select(ChecklistItem).where(ChecklistItem.id == vr.checklist_item_id)
        )
        ci = ci_result.scalars().first()
        if ci:
            actions.append(
                {
                    "priority": priority,
                    "action_type": "FIX_FAILED_ITEM",
                    "description": (
                        f"Resolve failed validation for '{ci.label}': "
                        f"{vr.reason or 'Validation failed'}"
                    ),
                    "item_key": ci.item_key,
                }
            )
            priority += 1

    # Priority 2: mandatory items with no evidence
    missing = await identify_missing_evidence(db, task_id)
    for m in missing:
        if not any(a["item_key"] == m["item_key"] for a in actions):
            actions.append(
                {
                    "priority": priority,
                    "action_type": "SUBMIT_MISSING_EVIDENCE",
                    "description": (
                        f"Submit required {m['evidence_type'].lower()} evidence "
                        f"for '{m['label']}'"
                    ),
                    "item_key": m["item_key"],
                }
            )
            priority += 1

    # Priority 3: unresolved contradictions
    contr_result = await db.execute(
        select(Contradiction).where(
            Contradiction.task_id == task_id,
            Contradiction.resolved.is_(False),
        )
    )
    contradictions = contr_result.scalars().all()
    for c in contradictions:
        actions.append(
            {
                "priority": priority,
                "action_type": "RESOLVE_CONTRADICTION",
                "description": (
                    f"Resolve conflict in '{c.field_name}': "
                    f"value '{c.value_1}' ({c.source_type_1.value}) "
                    f"vs '{c.value_2}' ({c.source_type_2.value})"
                ),
                "item_key": c.field_name,
            }
        )
        priority += 1

    # Priority 4: optional outstanding items
    optional_result = await db.execute(
        select(ChecklistItem).where(
            ChecklistItem.task_id == task_id,
            ChecklistItem.mandatory.is_(False),
            ChecklistItem.status == ChecklistItemStatus.PENDING,
        )
    )
    optional_items = optional_result.scalars().all()
    for item in optional_items:
        actions.append(
            {
                "priority": priority,
                "action_type": "OPTIONAL_ITEM",
                "description": f"Optional: submit evidence for '{item.label}'",
                "item_key": item.item_key,
            }
        )
        priority += 1

    await emit_agent_event(
        db,
        task_id,
        "NEXT_ACTION_GENERATED",
        f"Generated {len(actions)} next action(s)",
        tool_name="generate_next_action",
        output_summary=(
            f"{len(actions)} actions: {[a['action_type'] for a in actions[:3]]}"
        ),
    )

    return actions


# ---------------------------------------------------------------------------
# Tool 8: validate_task_evidence
# ---------------------------------------------------------------------------


async def validate_task_evidence(db: AsyncSession, task_id: int) -> list[dict]:
    """Run the deterministic validation engine and return structured results.

    Falls back to an empty stub when the engine module is not yet implemented.
    If all results pass and no contradictions are open, transitions the task to
    READY_FOR_REVIEW.
    """
    try:
        from backend.engine.validator import run_validation

        results: list[dict] = await run_validation(db, task_id)
    except ImportError:
        await emit_agent_event(
            db,
            task_id,
            "VALIDATION_COMPLETED",
            "Validation engine not yet implemented — returning stub result",
            tool_name="validate_task_evidence",
        )
        return []

    pass_count = sum(1 for r in results if r.get("status") == "PASS")
    fail_count = sum(1 for r in results if r.get("status") == "FAIL")

    await emit_agent_event(
        db,
        task_id,
        "VALIDATION_COMPLETED",
        f"Validation complete: {pass_count} PASS, {fail_count} FAIL",
        tool_name="validate_task_evidence",
        output_summary=f"PASS={pass_count} FAIL={fail_count}",
    )

    # Auto-advance to READY_FOR_REVIEW when all mandatory items pass
    if fail_count == 0 and len(results) > 0:
        contr_result = await db.execute(
            select(Contradiction).where(
                Contradiction.task_id == task_id,
                Contradiction.resolved.is_(False),
            )
        )
        open_contradictions = contr_result.scalars().all()

        if not open_contradictions:
            task_result = await db.execute(select(Task).where(Task.id == task_id))
            task = task_result.scalars().first()
            if task and task.status not in (
                TaskStatus.READY_FOR_REVIEW,
                TaskStatus.COMPLETED,
                TaskStatus.ESCALATED,
            ):
                try:
                    await transition_task(db, task, TaskStatus.READY_FOR_REVIEW)
                    await emit_agent_event(
                        db,
                        task_id,
                        "TASK_READY_FOR_REVIEW",
                        "All mandatory items pass — task is ready for review",
                        tool_name="validate_task_evidence",
                    )
                except InvalidTransitionError:
                    pass

    return results


# ---------------------------------------------------------------------------
# Tool 9: analyse_uploaded_image
# ---------------------------------------------------------------------------


async def analyse_uploaded_image(
    db: AsyncSession,
    task_id: int,
    evidence_record_id: int,
    image_b64: str,
    checklist_item_key: str,
) -> dict:
    """Send a base-64 image to the LLM vision provider and update the EvidenceRecord.

    Falls back gracefully when the LLM provider is unavailable.
    """
    er_result = await db.execute(
        select(EvidenceRecord).where(EvidenceRecord.id == evidence_record_id)
    )
    record = er_result.scalars().first()
    if not record:
        return {"error": f"EvidenceRecord {evidence_record_id} not found"}

    try:
        from backend.llm.provider import get_llm_provider
        from backend.config import get_settings

        settings = get_settings()
        provider = get_llm_provider()

        prompt = (
            "Analyse this image for a warehouse package inspection. "
            f"This is evidence for checklist item: '{checklist_item_key}'. "
            "Extract observable facts only — do NOT invent measurements, serial "
            "numbers, or counts. If a value is not clearly legible, mark it as "
            "uncertain. Return JSON: {\"description\": str, \"extracted_facts\": "
            "{key: value}, \"confidence\": float 0-1, \"uncertain_items\": [str]}"
        )

        result = await provider.analyse_image(
            image_b64, prompt, settings.GROQ_VISION_MODEL
        )

        confidence = float(result.get("confidence", 0.5))
        description = result.get("description", "Image analysed")
        extracted_facts = result.get("extracted_facts", {})

        # extracted_value is write-once
        if record.extracted_value is None:
            record.extracted_value = (
                json.dumps(extracted_facts) if extracted_facts else description
            )
            record.confidence = confidence
            record.verification_status = (
                EvidenceVerificationStatus.VERIFIED
                if confidence >= 0.80
                else EvidenceVerificationStatus.UNVERIFIED
            )
            db.add(record)
            await db.flush()

        await emit_agent_event(
            db,
            task_id,
            "IMAGE_ANALYSED",
            f"Image analysed for '{checklist_item_key}' (confidence={confidence:.2f})",
            tool_name="analyse_uploaded_image",
            input_params={
                "checklist_item_key": checklist_item_key,
                "evidence_record_id": evidence_record_id,
            },
            output_summary=(
                f"confidence={confidence:.2f}, "
                f"status={record.verification_status.value}"
            ),
        )

        return {
            "description": description,
            "extracted_facts": extracted_facts,
            "confidence": confidence,
        }

    except Exception as exc:
        await emit_agent_event(
            db,
            task_id,
            "IMAGE_ANALYSIS_FAILED",
            f"Image analysis failed for '{checklist_item_key}': {str(exc)[:200]}",
            tool_name="analyse_uploaded_image",
            output_summary=f"error: {str(exc)[:100]}",
        )
        record.verification_status = EvidenceVerificationStatus.UNVERIFIED
        db.add(record)
        await db.flush()
        return {
            "status": "LLM_UNAVAILABLE",
            "message": (
                "Image analysis is temporarily unavailable. "
                "Please describe the image content manually."
            ),
            "last_known_next_action": await identify_missing_evidence(db, task_id),
        }


# ---------------------------------------------------------------------------
# Tool 10: extract_document_fields
# ---------------------------------------------------------------------------


async def extract_document_fields(
    db: AsyncSession,
    task_id: int,
    evidence_record_id: int,
    file_path: str,
    checklist_item_key: str,
) -> dict:
    """Extract structured fields from a PDF or image document via LLM.

    Returns a dict with key ``fields`` (list of extracted field dicts).
    Falls back gracefully when processing modules are not yet implemented.
    """
    try:
        from pathlib import Path
        from backend.processing.document_extraction import (
            extract_text_from_pdf,
            extract_text_from_image,
            extract_text_with_ocr,
        )
        from backend.llm.provider import get_llm_provider
        from backend.config import get_settings
        from backend.taskpack.loader import get_task_pack

        settings = get_settings()

        # Read raw bytes from disk before passing to extraction helpers
        file_bytes = Path(file_path).read_bytes()
        if file_path.lower().endswith(".pdf"):
            text = extract_text_from_pdf(file_bytes)
            if not text.strip():
                text = extract_text_with_ocr(file_bytes, mime_type="application/pdf")
        else:
            text = extract_text_from_image(file_bytes)

        if not text.strip():
            raise ValueError("No text could be extracted from the document")

        # Discover expected fields from the task pack
        task_result = await db.execute(select(Task).where(Task.id == task_id))
        task = task_result.scalars().first()

        pack = get_task_pack()
        task_def: Optional[dict] = None
        for t in pack.get("tasks", []):
            if task and t["id"] == task.task_pack_id:
                task_def = t
                break

        field_names = [
            item["key"] for item in (task_def or {}).get("checklist_items", [])
        ]

        provider = get_llm_provider()
        prompt = (
            "Extract the following fields from this delivery document text. "
            f"Fields to extract: {field_names}. "
            "Return JSON: {\"fields\": [{\"field_name\": str, \"value\": str, "
            "\"confidence\": float 0-1, \"source_ref\": str}]}. "
            "Set confidence based on how clearly the field appears in the text. "
            "Do NOT invent values — if a field is not present, omit it from the array.\n\n"
            f"Document text:\n{text[:3000]}"
        )

        result = await provider.complete(
            prompt,
            settings.GROQ_TEXT_MODEL,
            response_format={"type": "json_object"},
        )
        fields = result.get("fields", [])

        # Persist EvidenceRecords for each extracted field
        created_records: list[dict] = []
        for field in fields:
            confidence = float(field.get("confidence", 0.5))
            if confidence >= 0.85:
                confidence_label = "HIGH"
                v_status = EvidenceVerificationStatus.VERIFIED
            elif confidence >= 0.60:
                confidence_label = "MEDIUM"
                v_status = EvidenceVerificationStatus.UNVERIFIED
            else:
                confidence_label = "LOW"
                v_status = EvidenceVerificationStatus.UNVERIFIED

            ci_result = await db.execute(
                select(ChecklistItem).where(
                    ChecklistItem.task_id == task_id,
                    ChecklistItem.item_key == field["field_name"],
                )
            )
            ci = ci_result.scalars().first()
            if ci:
                new_record = EvidenceRecord(
                    task_id=task_id,
                    checklist_item_id=ci.id,
                    source_type=EvidenceSourceType.DOCUMENT,
                    original_ref=f"doc_{evidence_record_id}_{field['field_name']}",
                    extracted_value=field.get("value"),
                    confidence=confidence,
                    verification_status=v_status,
                )
                db.add(new_record)
                created_records.append(
                    {
                        "field_name": field["field_name"],
                        "value": field.get("value"),
                        "confidence": confidence,
                        "confidence_label": confidence_label,
                        "source_ref": field.get("source_ref", ""),
                    }
                )

        await db.flush()

        await emit_agent_event(
            db,
            task_id,
            "DOCUMENT_EXTRACTED",
            f"Extracted {len(created_records)} field(s) from document",
            tool_name="extract_document_fields",
            input_params={
                "file_path": file_path,
                "checklist_item_key": checklist_item_key,
            },
            output_summary=f"{len(created_records)} fields extracted",
        )

        return {"fields": created_records}

    except Exception as exc:
        await emit_agent_event(
            db,
            task_id,
            "DOCUMENT_EXTRACTION_FAILED",
            f"Document extraction failed: {str(exc)[:200]}",
            tool_name="extract_document_fields",
            output_summary=f"error: {str(exc)[:100]}",
        )
        return {
            "status": "EXTRACTION_FAILED",
            "message": (
                f"Document extraction failed: {str(exc)[:200]}. "
                "Please enter all mandatory fields manually."
            ),
            "fields": [],
        }


# ---------------------------------------------------------------------------
# Tool 11: generate_task_dossier
# ---------------------------------------------------------------------------


async def generate_task_dossier(db: AsyncSession, task_id: int) -> dict:
    """Generate a PDF TaskDossier for a task in READY_FOR_REVIEW or ESCALATED state.

    Falls back gracefully when the PDF generator is not yet implemented.
    """
    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        return {"error": f"Task {task_id} not found"}

    if task.status not in (TaskStatus.READY_FOR_REVIEW, TaskStatus.ESCALATED):
        return {
            "error": (
                f"Task must be in READY_FOR_REVIEW or ESCALATED state to generate a "
                f"dossier. Current state: {task.status.value}"
            ),
            "current_state": task.status.value,
            "required_states": ["READY_FOR_REVIEW", "ESCALATED"],
        }

    try:
        from sqlalchemy.orm import selectinload
        from backend.pdf.dossier_generator import generate_dossier
        from backend.config import get_settings
        from backend.models.dossier import TaskDossier

        task_loaded_result = await db.execute(
            select(Task)
            .options(
                selectinload(Task.checklist_items).selectinload(
                    ChecklistItem.evidence_records
                ),
                selectinload(Task.evidence_records),
                selectinload(Task.observations),
                selectinload(Task.validation_results),
                selectinload(Task.contradictions),
                selectinload(Task.escalations),
            )
            .where(Task.id == task_id)
        )
        task_loaded = task_loaded_result.scalars().first()
        if not task_loaded:
            return {"error": f"Task {task_id} not found"}

        settings = get_settings()
        file_path: str = await generate_dossier(
            task_loaded, settings.UPLOAD_BASE_DIR
        )

        download_url = f"/api/tasks/{task_id}/dossier/download"
        dossier = TaskDossier(
            task_id=task_id,
            file_path=file_path,
            download_url=download_url,
        )
        db.add(dossier)
        await db.flush()

        await emit_agent_event(
            db,
            task_id,
            "DOSSIER_GENERATED",
            "Task dossier generated successfully",
            tool_name="generate_task_dossier",
            output_summary=f"file_path={file_path}",
        )

        return {
            "dossier_id": dossier.id,
            "download_url": download_url,
            "file_path": file_path,
        }

    except Exception as exc:
        await emit_agent_event(
            db,
            task_id,
            "DOSSIER_GENERATION_FAILED",
            f"Dossier generation failed: {str(exc)[:200]}",
            tool_name="generate_task_dossier",
            output_summary=f"error: {str(exc)[:100]}",
        )
        return {"error": f"Dossier generation failed: {str(exc)[:200]}"}
