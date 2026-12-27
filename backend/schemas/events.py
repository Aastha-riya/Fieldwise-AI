from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class AgentEventResponse(BaseModel):
    id: int
    task_id: int
    event_type: str
    tool_name: Optional[str]
    description: str
    input_params_json: Optional[str]
    output_summary: Optional[str]
    created_at: datetime
    model_config = {"from_attributes": True}
