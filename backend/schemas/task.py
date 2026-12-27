from __future__ import annotations
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel

from backend.schemas.evidence import EvidenceRecordResponse
from backend.schemas.events import AgentEventResponse


class TaskCreateRequest(BaseModel):
    task_pack_id: str
    worker_id: str
    title: str
    description: Optional[str] = None


class ChecklistItemResponse(BaseModel):
    id: int
    task_id: int
    item_key: str
    label: str
    description: Optional[str]
    mandatory: bool
    evidence_type: str
    status: str
    order_index: int
    model_config = {"from_attributes": True}


class TaskResponse(BaseModel):
    id: int
    title: str
    description: Optional[str]
    status: str
    worker_id: str
    task_pack_id: str
    created_at: datetime
    updated_at: datetime
    checklist_items: List[ChecklistItemResponse] = []
    evidence_records: List[EvidenceRecordResponse] = []
    agent_events: List[AgentEventResponse] = []
    model_config = {"from_attributes": True}


class TaskSummaryResponse(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    status: str
    worker_id: str
    task_pack_id: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    checklist_progress: float = 0.0
    model_config = {"from_attributes": True}
