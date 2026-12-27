"""Deterministic validation engine for FIELDWISE AI.

This module evaluates Task Pack validation rules against EvidenceRecords using
deterministic Python code. The LLM is never consulted for validation outcomes.
"""
from __future__ import annotations

import logging
import re
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.task import Task, TaskStatus, ChecklistItem
from backend.models.evidence import EvidenceRecord, EvidenceVerificationStatus, EvidenceSourceType
from backend.models.validation import ValidationResult, ValidationStatus, DeterminedBy, Contradiction
from backend.taskpack.loader import get_task_pack
from backend.engine.contradiction import create_contradiction
from backend.agent.state_machine import transition_task, InvalidTransitionError

logger = logging.getLogger(__name__)


async def run_validation(db: AsyncSession, task_id: int) -> list[dict]:
    """Run all Task Pack validation rules for the given task.

    Returns a list of dicts representing ValidationResult rows.
    Each dict has: checklist_item_key, status, rule_id, reason, determined_by.

    Applies rules deterministically — LLM is never called.
    """
    # Fetch task
    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        return []

    # Load task pack definition
    pack = get_task_pack()
    task_def = None
    for t in pack.get("tasks", []):
        if t["id"] == task.task_pack_id:
            task_def = t
            break

    if not task_def:
        logger.warning("Task pack definition '%s' not found", task.task_pack_id)
        return []

    # Build rule lookup by rule_id
    rules_by_id = {r["rule_id"]: r for r in task_def.get("validation_rules", [])}

    # Fetch all checklist items for this task
    ci_result = await db.execute(
        select(ChecklistItem).where(ChecklistItem.task_id == task_id).order_by(ChecklistItem.order_index)
    )
    checklist_items = ci_result.scalars().all()

    results = []
    all_mandatory_pass = True

    for item in checklist_items:
        # Get rule IDs for this checklist item from task pack
        pack_item = next(
            (ci for ci in task_def.get("checklist_items", []) if ci["key"] == item.item_key),
            None,
        )
        rule_ids = (pack_item or {}).get("validation_rule_ids", [])

        if not rule_ids:
            # No rules: mandatory items without rules default to checking evidence presence
            if item.mandatory:
                er_result = await db.execute(
                    select(EvidenceRecord).where(
                        EvidenceRecord.task_id == task_id,
                        EvidenceRecord.checklist_item_id == item.id,
                        EvidenceRecord.verification_status != EvidenceVerificationStatus.MISSING,
                    )
                )
                evidence = er_result.scalars().first()
                status = ValidationStatus.PASS if evidence else ValidationStatus.FAIL
                reason = "Evidence present" if evidence else "No evidence submitted for mandatory item"
                result = await _save_validation_result(db, task_id, item.id, status, None, reason)
                if status == ValidationStatus.FAIL:
                    all_mandatory_pass = False
                results.append(_result_to_dict(result, item.item_key))
            continue

        # Evaluate each rule
        item_results = []
        for rule_id in rule_ids:
            rule = rules_by_id.get(rule_id)
            if not rule:
                continue

            status, reason = await _evaluate_rule(db, task_id, task_def, item, rule)
            result = await _save_validation_result(db, task_id, item.id, status, rule_id, reason)
            item_results.append((status, result, item.item_key))

        # For this checklist item, the final status is FAIL if any rule fails
        final_status = ValidationStatus.PASS
        for s, r, key in item_results:
            if s == ValidationStatus.FAIL:
                final_status = ValidationStatus.FAIL
            results.append(_result_to_dict(r, key))

        if item.mandatory and final_status == ValidationStatus.FAIL:
            all_mandatory_pass = False

    # Check unresolved contradictions
    contr_result = await db.execute(
        select(Contradiction).where(
            Contradiction.task_id == task_id,
            Contradiction.resolved == False,  # noqa: E712
        )
    )
    open_contradictions = contr_result.scalars().all()

    # Transition to READY_FOR_REVIEW if all mandatory items pass and no contradictions
    if all_mandatory_pass and not open_contradictions and results:
        if task.status not in (TaskStatus.READY_FOR_REVIEW, TaskStatus.COMPLETED, TaskStatus.ESCALATED):
            try:
                await transition_task(db, task, TaskStatus.READY_FOR_REVIEW)
                logger.info("Task %d transitioned to READY_FOR_REVIEW after validation", task_id)
            except InvalidTransitionError:
                pass

    return results


async def _evaluate_rule(
    db: AsyncSession,
    task_id: int,
    task_def: dict,
    item: ChecklistItem,
    rule: dict,
) -> tuple[ValidationStatus, str]:
    """Evaluate a single validation rule and return (status, reason).

    This function is deterministic — it never calls the LLM.
    """
    rule_type = rule.get("type")

    if rule_type == "MANDATORY_PRESENT":
        return await _check_mandatory_present(db, task_id, item)

    elif rule_type == "NUMERIC_COMPARISON":
        return await _check_numeric_comparison(db, task_id, task_def, item, rule)

    elif rule_type == "REGEX_MATCH":
        return await _check_regex_match(db, task_id, item, rule)

    elif rule_type == "ENUM_VALUE":
        return await _check_enum_value(db, task_id, item, rule)

    else:
        return ValidationStatus.UNVERIFIED, f"Unknown rule type: {rule_type}"


async def _check_mandatory_present(
    db: AsyncSession, task_id: int, item: ChecklistItem
) -> tuple[ValidationStatus, str]:
    """MANDATORY_PRESENT: pass if any non-MISSING EvidenceRecord exists."""
    er_result = await db.execute(
        select(EvidenceRecord).where(
            EvidenceRecord.task_id == task_id,
            EvidenceRecord.checklist_item_id == item.id,
            EvidenceRecord.verification_status != EvidenceVerificationStatus.MISSING,
        )
    )
    evidence = er_result.scalars().first()
    if evidence and evidence.extracted_value:
        return ValidationStatus.PASS, "Value present"
    elif evidence:
        return ValidationStatus.PASS, "Evidence record present"
    else:
        return ValidationStatus.FAIL, f"Mandatory field '{item.item_key}' has no evidence"


async def _check_numeric_comparison(
    db: AsyncSession,
    task_id: int,
    task_def: dict,
    item: ChecklistItem,
    rule: dict,
) -> tuple[ValidationStatus, str]:
    """NUMERIC_COMPARISON / WITHIN_TOLERANCE: compare observed vs expected values."""
    operator = rule.get("operator", "EQ")
    reference_field = rule.get("value")  # e.g., "expected_package_count"
    tolerance = float(rule.get("tolerance", 0))

    # Get this item's evidence value (observed)
    er_result = await db.execute(
        select(EvidenceRecord).where(
            EvidenceRecord.task_id == task_id,
            EvidenceRecord.checklist_item_id == item.id,
            EvidenceRecord.extracted_value != None,  # noqa: E711
        )
    )
    obs_record = er_result.scalars().first()

    if not obs_record or not obs_record.extracted_value:
        return ValidationStatus.FAIL, f"No value provided for '{item.item_key}'"

    try:
        observed = float(obs_record.extracted_value)
    except (ValueError, TypeError):
        return ValidationStatus.FAIL, f"Value '{obs_record.extracted_value}' is not numeric"

    # Get reference field value if specified
    if reference_field:
        ref_ci_result = await db.execute(
            select(ChecklistItem).where(
                ChecklistItem.task_id == task_id,
                ChecklistItem.item_key == reference_field,
            )
        )
        ref_ci = ref_ci_result.scalars().first()
        if not ref_ci:
            return ValidationStatus.FAIL, f"Reference field '{reference_field}' not found"

        ref_er_result = await db.execute(
            select(EvidenceRecord).where(
                EvidenceRecord.task_id == task_id,
                EvidenceRecord.checklist_item_id == ref_ci.id,
                EvidenceRecord.extracted_value != None,  # noqa: E711
            )
        )
        ref_record = ref_er_result.scalars().first()
        if not ref_record or not ref_record.extracted_value:
            return ValidationStatus.FAIL, f"No value for reference field '{reference_field}'"

        try:
            expected = float(ref_record.extracted_value)
        except (ValueError, TypeError):
            return ValidationStatus.FAIL, f"Reference value '{ref_record.extracted_value}' is not numeric"

        if operator == "WITHIN_TOLERANCE":
            diff = abs(observed - expected)
            if diff <= tolerance:
                return ValidationStatus.PASS, f"Observed {observed} matches expected {expected} (tolerance {tolerance})"
            else:
                await create_contradiction(
                    db, task_id,
                    ref_record.id, obs_record.id,
                    item.item_key,
                    str(expected), str(observed),
                    ref_record.source_type, obs_record.source_type,
                )
                return ValidationStatus.FAIL, f"Observed {observed} \u2260 expected {expected} (tolerance {tolerance}, diff {diff})"

        elif operator == "EQ":
            if observed == expected:
                return ValidationStatus.PASS, f"Value {observed} equals expected {expected}"
            return ValidationStatus.FAIL, f"Value {observed} \u2260 expected {expected}"
        elif operator == "LTE":
            if observed <= expected:
                return ValidationStatus.PASS, f"{observed} \u2264 {expected}"
            return ValidationStatus.FAIL, f"{observed} > {expected}"
        elif operator == "GTE":
            if observed >= expected:
                return ValidationStatus.PASS, f"{observed} \u2265 {expected}"
            return ValidationStatus.FAIL, f"{observed} < {expected}"
        elif operator == "LT":
            if observed < expected:
                return ValidationStatus.PASS, f"{observed} < {expected}"
            return ValidationStatus.FAIL, f"{observed} \u2265 {expected}"
        elif operator == "GT":
            if observed > expected:
                return ValidationStatus.PASS, f"{observed} > {expected}"
            return ValidationStatus.FAIL, f"{observed} \u2264 {expected}"

    return ValidationStatus.UNVERIFIED, "Numeric comparison could not be performed"


async def _check_regex_match(
    db: AsyncSession, task_id: int, item: ChecklistItem, rule: dict
) -> tuple[ValidationStatus, str]:
    """REGEX_MATCH: check extracted_value matches the pattern."""
    pattern = rule.get("value", "")
    er_result = await db.execute(
        select(EvidenceRecord).where(
            EvidenceRecord.task_id == task_id,
            EvidenceRecord.checklist_item_id == item.id,
            EvidenceRecord.extracted_value != None,  # noqa: E711
        )
    )
    record = er_result.scalars().first()
    if not record or not record.extracted_value:
        return ValidationStatus.FAIL, f"No value for regex check on '{item.item_key}'"

    try:
        if re.search(str(pattern), record.extracted_value):
            return ValidationStatus.PASS, f"Value matches pattern '{pattern}'"
        return ValidationStatus.FAIL, f"Value '{record.extracted_value}' does not match pattern '{pattern}'"
    except re.error as exc:
        return ValidationStatus.UNVERIFIED, f"Invalid regex pattern: {exc}"


async def _check_enum_value(
    db: AsyncSession, task_id: int, item: ChecklistItem, rule: dict
) -> tuple[ValidationStatus, str]:
    """ENUM_VALUE / IN: check extracted_value is in allowed set."""
    allowed_values = rule.get("value", [])
    if isinstance(allowed_values, str):
        allowed_values = [allowed_values]

    er_result = await db.execute(
        select(EvidenceRecord).where(
            EvidenceRecord.task_id == task_id,
            EvidenceRecord.checklist_item_id == item.id,
            EvidenceRecord.extracted_value != None,  # noqa: E711
        )
    )
    record = er_result.scalars().first()
    if not record or not record.extracted_value:
        return ValidationStatus.FAIL, f"No value for enum check on '{item.item_key}'"

    if record.extracted_value in allowed_values:
        return ValidationStatus.PASS, f"Value '{record.extracted_value}' is in allowed set"
    return ValidationStatus.FAIL, f"Value '{record.extracted_value}' not in {allowed_values}"


async def _save_validation_result(
    db: AsyncSession,
    task_id: int,
    checklist_item_id: int,
    status: ValidationStatus,
    rule_id: Optional[str],
    reason: str,
) -> ValidationResult:
    """Persist a ValidationResult row and return it."""
    vr = ValidationResult(
        task_id=task_id,
        checklist_item_id=checklist_item_id,
        status=status,
        rule_id=rule_id,
        reason=reason,
        determined_by=DeterminedBy.DETERMINISTIC,
    )
    db.add(vr)
    await db.flush()
    return vr


def _result_to_dict(result: ValidationResult, item_key: str) -> dict:
    return {
        "checklist_item_key": item_key,
        "status": result.status.value,
        "rule_id": result.rule_id,
        "reason": result.reason,
        "determined_by": result.determined_by.value,
    }


def handle_llm_validation_response(
    llm_result: dict,
    deterministic_result: ValidationResult,
) -> ValidationResult:
    """Compare LLM validation output against deterministic result.

    If the LLM disagrees, the deterministic result is ALWAYS retained.
    The result's determined_by is updated to LLM_OVERRIDE_REJECTED to record the event.

    This function does NOT write to the database — the caller is responsible for
    emitting the LLM_OVERRIDE_REJECTED AgentEvent.
    """
    llm_status = llm_result.get("status", "")
    if llm_status and llm_status != deterministic_result.status.value:
        logger.warning(
            "LLM suggested %s for rule %s; deterministic result %s retained.",
            llm_status,
            deterministic_result.rule_id,
            deterministic_result.status.value,
        )
        deterministic_result.determined_by = DeterminedBy.LLM_OVERRIDE_REJECTED
    return deterministic_result
