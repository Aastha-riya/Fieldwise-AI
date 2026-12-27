"""Task Pack JSON Schema definition."""
from __future__ import annotations

TASK_PACK_JSON_SCHEMA: dict = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "FieldwiseTaskPack",
    "type": "object",
    "required": ["version", "pack_id", "name", "tasks"],
    "properties": {
        "version": {"type": "string", "pattern": r"^\d+\.\d+\.\d+$"},
        "pack_id": {"type": "string"},
        "name": {"type": "string"},
        "tasks": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["id", "title", "checklist_items"],
                "properties": {
                    "id": {"type": "string"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "checklist_items": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "object",
                            "required": ["key", "label", "mandatory", "evidence_type"],
                            "properties": {
                                "key": {"type": "string"},
                                "label": {"type": "string"},
                                "description": {"type": "string"},
                                "mandatory": {"type": "boolean"},
                                "evidence_type": {
                                    "type": "string",
                                    "enum": ["IMAGE", "DOCUMENT", "VOICE", "MANUAL"],
                                },
                                "order_index": {"type": "integer", "minimum": 0},
                                "validation_rule_ids": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                },
                            },
                        },
                    },
                    "validation_rules": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["rule_id", "type", "field", "operator"],
                            "properties": {
                                "rule_id": {"type": "string"},
                                "type": {
                                    "type": "string",
                                    "enum": [
                                        "MANDATORY_PRESENT",
                                        "NUMERIC_COMPARISON",
                                        "REGEX_MATCH",
                                        "ENUM_VALUE",
                                    ],
                                },
                                "field": {"type": "string"},
                                "operator": {
                                    "type": "string",
                                    "enum": [
                                        "EQ",
                                        "LTE",
                                        "GTE",
                                        "LT",
                                        "GT",
                                        "WITHIN_TOLERANCE",
                                        "REGEX",
                                        "IN",
                                    ],
                                },
                                "value": {},
                                "tolerance": {"type": "number", "minimum": 0},
                            },
                        },
                    },
                },
            },
        },
    },
}
