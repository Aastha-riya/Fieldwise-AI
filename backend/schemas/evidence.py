from __future__ import annotations
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


class ObservationCreateRequest(BaseModel):
    original_transcript: str
    edited_text: Optional[str] = None
    language: str = "en-US"
    source: str = "VOICE"
    checklist_item_key: Optional[str] = None


class EvidenceRecordResponse(BaseModel):
    id: int
    task_id: int
    checklist_item_id: int
    source_type: str
    original_ref: str
    extracted_value: Optional[str]
    confidence: float
    verification_status: str
    file_path: Optional[str]
    quality_status: Optional[str]
    created_at: datetime
    model_config = {"from_attributes": True}


class ObservationResponse(BaseModel):
    id: int
    task_id: int
    checklist_item_id: Optional[int]
    original_transcript: str
    edited_text: Optional[str]
    language: str
    source: str
    created_at: datetime
    model_config = {"from_attributes": True}


class ImageUploadResponse(BaseModel):
    evidence_record_id: int
    quality_status: str
    laplacian_variance: float
    confidence: float
    checklist_item_key: str
    action: Optional[str] = None
