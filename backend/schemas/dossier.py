from __future__ import annotations
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


class DossierResponse(BaseModel):
    dossier_id: int
    download_url: str
    generated_at: datetime
    model_config = {"from_attributes": True}


class ValidationResultResponse(BaseModel):
    checklist_item_key: str
    status: str
    rule_id: Optional[str]
    reason: Optional[str]
    determined_by: str


class ContradictionResponse(BaseModel):
    id: int
    task_id: int
    evidence_record_id_1: int
    evidence_record_id_2: int
    field_name: str
    value_1: str
    value_2: str
    source_type_1: str
    source_type_2: str
    resolved: bool
    created_at: datetime
    model_config = {"from_attributes": True}


class MissingEvidenceResponse(BaseModel):
    item_key: str
    label: str
    evidence_type: str
    mandatory: bool


class EscalationResponse(BaseModel):
    id: int
    task_id: int
    reason: str
    category: str
    created_at: datetime
    already_escalated: bool = False
    model_config = {"from_attributes": True}
