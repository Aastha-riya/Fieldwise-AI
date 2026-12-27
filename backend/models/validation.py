from __future__ import annotations

from datetime import datetime
from enum import Enum as PyEnum
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base
from backend.models.evidence import EvidenceSourceType

if TYPE_CHECKING:
    from backend.models.task import Task, ChecklistItem


class ValidationStatus(str, PyEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNVERIFIED = "UNVERIFIED"


class DeterminedBy(str, PyEnum):
    DETERMINISTIC = "DETERMINISTIC"
    LLM_OVERRIDE_REJECTED = "LLM_OVERRIDE_REJECTED"


class ValidationResult(Base):
    __tablename__ = "validation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), nullable=False)
    checklist_item_id: Mapped[int] = mapped_column(
        ForeignKey("checklist_items.id"), nullable=False
    )
    status: Mapped[ValidationStatus] = mapped_column(
        SQLEnum(ValidationStatus), nullable=False
    )
    rule_id: Mapped[Optional[str]] = mapped_column(String(255))
    reason: Mapped[Optional[str]] = mapped_column(Text)
    determined_by: Mapped[DeterminedBy] = mapped_column(
        SQLEnum(DeterminedBy), default=DeterminedBy.DETERMINISTIC
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now()
    )

    task: Mapped["Task"] = relationship(back_populates="validation_results")
    checklist_item: Mapped["ChecklistItem"] = relationship(
        back_populates="validation_results"
    )


class Contradiction(Base):
    __tablename__ = "contradictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), nullable=False)
    evidence_record_id_1: Mapped[int] = mapped_column(
        ForeignKey("evidence_records.id"), nullable=False
    )
    evidence_record_id_2: Mapped[int] = mapped_column(
        ForeignKey("evidence_records.id"), nullable=False
    )
    field_name: Mapped[str] = mapped_column(String(255), nullable=False)
    value_1: Mapped[str] = mapped_column(Text, nullable=False)
    value_2: Mapped[str] = mapped_column(Text, nullable=False)
    source_type_1: Mapped[EvidenceSourceType] = mapped_column(
        SQLEnum(EvidenceSourceType), nullable=False
    )
    source_type_2: Mapped[EvidenceSourceType] = mapped_column(
        SQLEnum(EvidenceSourceType), nullable=False
    )
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now()
    )

    task: Mapped["Task"] = relationship(back_populates="contradictions")
