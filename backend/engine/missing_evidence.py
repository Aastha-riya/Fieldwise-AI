"""Missing evidence identification for FIELDWISE AI."""
from __future__ import annotations
import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.task import ChecklistItem
from backend.models.evidence import EvidenceRecord, EvidenceVerificationStatus

logger = logging.getLogger(__name__)

async def get_missing_evidence(db: AsyncSession, task_id: int) -> list[dict]:
    """Return mandatory ChecklistItems that have no non-MISSING EvidenceRecord.

    Returns a list of dicts with item_key, label, evidence_type, mandatory.
    """
    ci_result = await db.execute(
        select(ChecklistItem).where(
            ChecklistItem.task_id == task_id,
            ChecklistItem.mandatory.is_(True),
        )
    )
    mandatory_items = ci_result.scalars().all()

    missing = []
    for item in mandatory_items:
        er_result = await db.execute(
            select(EvidenceRecord).where(
                EvidenceRecord.task_id == task_id,
                EvidenceRecord.checklist_item_id == item.id,
                EvidenceRecord.verification_status != EvidenceVerificationStatus.MISSING,
            )
        )
        evidence = er_result.scalars().first()
        if not evidence:
            missing.append({
                "item_key": item.item_key,
                "label": item.label,
                "evidence_type": item.evidence_type,
                "mandatory": True,
            })

    return missing
