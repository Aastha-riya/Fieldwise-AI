"""Task Pack file loading and singleton accessor."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Optional

from backend.config import get_settings
from backend.taskpack.validator import TaskPackValidationError, validate_task_pack

logger = logging.getLogger(__name__)

SAMPLE_TASK_PACK: dict = {
    "version": "1.0.0",
    "pack_id": "warehouse-inbound-v1",
    "name": "Warehouse Inbound Package Inspection",
    "tasks": [
        {
            "id": "inbound_inspection",
            "title": "Inbound Package Inspection and Receiving Verification",
            "description": (
                "Verify shipment reference, record package counts, photograph labels "
                "and condition, record observations, upload delivery document."
            ),
            "checklist_items": [
                {
                    "key": "shipment_reference",
                    "label": "Verify Shipment Reference",
                    "description": "Confirm the shipment reference number matches the delivery document.",
                    "mandatory": True,
                    "evidence_type": "DOCUMENT",
                    "order_index": 1,
                    "validation_rule_ids": ["rule_shipment_ref_present"],
                },
                {
                    "key": "expected_package_count",
                    "label": "Expected Package Count",
                    "description": "Record the expected number of packages from the delivery document.",
                    "mandatory": True,
                    "evidence_type": "DOCUMENT",
                    "order_index": 2,
                    "validation_rule_ids": ["rule_expected_count_present"],
                },
                {
                    "key": "observed_package_count",
                    "label": "Observed Package Count",
                    "description": "Count and record the actual number of packages received.",
                    "mandatory": True,
                    "evidence_type": "VOICE",
                    "order_index": 3,
                    "validation_rule_ids": ["rule_count_match"],
                },
                {
                    "key": "label_photograph",
                    "label": "Package Label Photograph",
                    "description": "Photograph the shipment label clearly showing tracking number and destination.",
                    "mandatory": True,
                    "evidence_type": "IMAGE",
                    "order_index": 4,
                    "validation_rule_ids": ["rule_label_photo_present"],
                },
                {
                    "key": "condition_photograph",
                    "label": "Package Condition Photograph",
                    "description": "Photograph the overall condition of received packages.",
                    "mandatory": True,
                    "evidence_type": "IMAGE",
                    "order_index": 5,
                    "validation_rule_ids": ["rule_condition_photo_present"],
                },
                {
                    "key": "condition_observation",
                    "label": "Condition Verbal Observation",
                    "description": "Describe the physical condition of the packages verbally.",
                    "mandatory": True,
                    "evidence_type": "VOICE",
                    "order_index": 6,
                    "validation_rule_ids": ["rule_condition_obs_present"],
                },
                {
                    "key": "delivery_document",
                    "label": "Delivery Document Upload",
                    "description": "Upload the signed delivery note or consignment document.",
                    "mandatory": True,
                    "evidence_type": "DOCUMENT",
                    "order_index": 7,
                    "validation_rule_ids": ["rule_delivery_doc_present"],
                },
                {
                    "key": "damage_note",
                    "label": "Damage Note (Optional)",
                    "description": "If any damage is observed, describe it here.",
                    "mandatory": False,
                    "evidence_type": "MANUAL",
                    "order_index": 8,
                    "validation_rule_ids": [],
                },
            ],
            "validation_rules": [
                {
                    "rule_id": "rule_shipment_ref_present",
                    "type": "MANDATORY_PRESENT",
                    "field": "shipment_reference",
                    "operator": "EQ",
                    "value": None,
                },
                {
                    "rule_id": "rule_expected_count_present",
                    "type": "MANDATORY_PRESENT",
                    "field": "expected_package_count",
                    "operator": "EQ",
                    "value": None,
                },
                {
                    "rule_id": "rule_count_match",
                    "type": "NUMERIC_COMPARISON",
                    "field": "observed_package_count",
                    "operator": "WITHIN_TOLERANCE",
                    "value": "expected_package_count",
                    "tolerance": 0,
                },
                {
                    "rule_id": "rule_label_photo_present",
                    "type": "MANDATORY_PRESENT",
                    "field": "label_photograph",
                    "operator": "EQ",
                    "value": None,
                },
                {
                    "rule_id": "rule_condition_photo_present",
                    "type": "MANDATORY_PRESENT",
                    "field": "condition_photograph",
                    "operator": "EQ",
                    "value": None,
                },
                {
                    "rule_id": "rule_condition_obs_present",
                    "type": "MANDATORY_PRESENT",
                    "field": "condition_observation",
                    "operator": "EQ",
                    "value": None,
                },
                {
                    "rule_id": "rule_delivery_doc_present",
                    "type": "MANDATORY_PRESENT",
                    "field": "delivery_document",
                    "operator": "EQ",
                    "value": None,
                },
            ],
        }
    ],
}

_task_pack_cache: Optional[dict] = None


def load_task_pack() -> dict:
    """Load and validate the task pack.

    Reads from the path given by the ``TASK_PACK_PATH`` environment variable.
    Falls back to the built-in sample pack when the variable is not set.

    Raises:
        TaskPackValidationError: when the loaded data fails schema validation.
        FileNotFoundError: when ``TASK_PACK_PATH`` points to a missing file.
    """
    global _task_pack_cache

    settings_path = get_settings().TASK_PACK_PATH or ""
    task_pack_path = (os.environ.get("TASK_PACK_PATH") or settings_path).strip()

    if task_pack_path:
        candidate = Path(task_pack_path)
        if candidate.is_dir():
            json_files = sorted(candidate.glob("*.json"))
            if json_files:
                candidate = json_files[0]
                logger.info("Loading task pack JSON from directory: %s", candidate)
                with open(candidate, "r", encoding="utf-8") as f:
                    data = json.load(f)
            else:
                logger.warning(
                    "TASK_PACK_PATH '%s' is a directory with no .json files — "
                    "falling back to built-in sample task pack (warehouse-inbound-v1)",
                    task_pack_path,
                )
                data = SAMPLE_TASK_PACK
        else:
            logger.info("Loading task pack from: %s", candidate)
            with open(candidate, "r", encoding="utf-8") as f:
                data = json.load(f)
    else:
        logger.info(
            "TASK_PACK_PATH not set — using built-in sample task pack (warehouse-inbound-v1)"
        )
        data = SAMPLE_TASK_PACK

    validate_task_pack(data)
    _task_pack_cache = data
    logger.info(
        "Task pack loaded: %s v%s (%d task(s))",
        data["name"],
        data["version"],
        len(data["tasks"]),
    )
    return data


def get_task_pack() -> dict:
    """Return the cached task pack. Calls load_task_pack() on first access."""
    global _task_pack_cache
    if _task_pack_cache is None:
        load_task_pack()
    return _task_pack_cache  # type: ignore[return-value]


def get_task_definition(task_pack_id: str) -> Optional[dict]:
    """Find a task definition by its ``id`` field within the loaded pack.

    Returns ``None`` if no task with that id exists.
    """
    pack = get_task_pack()
    for task in pack.get("tasks", []):
        if task.get("id") == task_pack_id:
            return task
    return None
