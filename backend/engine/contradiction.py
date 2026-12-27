"""Contradiction detection and creation for FIELDWISE AI."""
from __future__ import annotations
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.validation import Contradiction
from backend.models.evidence import EvidenceRecord, EvidenceVerificationStatus, EvidenceSourceType

logger = logging.getLogger(__name__)

async def create_contradiction(
    db: AsyncSession,
    task_id: int,
    record1_id: int,
    record2_id: int,
    field_name: str,
    value_1: str,
    value_2: str,
    source_type_1: EvidenceSourceType,
    source_type_2: EvidenceSourceType,
) -> Contradiction:
    """Create a Contradiction record and set both EvidenceRecords to CONFLICTING status."""
    from sqlalchemy import select

    # Set both records to CONFLICTING
    for record_id in (record1_id, record2_id):
        result = await db.execute(select(EvidenceRecord).where(EvidenceRecord.id == record_id))
        record = result.scalars().first()
        if record:
            record.verification_status = EvidenceVerificationStatus.CONFLICTING
            db.add(record)

    contradiction = Contradiction(
        task_id=task_id,
        evidence_record_id_1=record1_id,
        evidence_record_id_2=record2_id,
        field_name=field_name,
        value_1=value_1,
        value_2=value_2,
        source_type_1=source_type_1,
        source_type_2=source_type_2,
        resolved=False,
    )
    db.add(contradiction)
    await db.flush()
    logger.info("Contradiction created for field '%s': '%s' vs '%s'", field_name, value_1, value_2)
    return contradiction
