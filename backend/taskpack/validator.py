"""Task Pack schema validation."""
from __future__ import annotations

import jsonschema

from backend.taskpack.schema import TASK_PACK_JSON_SCHEMA


class TaskPackValidationError(Exception):
    def __init__(self, message: str, schema_path: str = "", violation: str = ""):
        super().__init__(message)
        self.schema_path = schema_path
        self.violation = violation


def validate_task_pack(data: dict) -> None:
    """Validate data against TASK_PACK_JSON_SCHEMA.

    Raises TaskPackValidationError on failure.
    """
    try:
        jsonschema.validate(instance=data, schema=TASK_PACK_JSON_SCHEMA)
    except jsonschema.ValidationError as exc:
        schema_path = " -> ".join(str(p) for p in exc.absolute_path) or "(root)"
        raise TaskPackValidationError(
            message=f"Task Pack validation failed at {schema_path}: {exc.message}",
            schema_path=schema_path,
            violation=exc.message,
        ) from exc
