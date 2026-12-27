from __future__ import annotations

from datetime import datetime
from enum import Enum as PyEnum
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base

if TYPE_CHECKING:
    from backend.models.task import Task, ChecklistItem


class EvidenceSourceType(str, PyEnum):
    IMAGE = "IMAGE"
    DOCUMENT = "DOCUMENT"
    VOICE = "VOICE"
    MANUAL = "MANUAL"


class EvidenceVerificationStatus(str, PyEnum):
    VERIFIED = "VERIFIED"
    UNVERIFIED = "UNVERIFIED"
    MISSING = "MISSING"
    CONFLICTING = "CONFLICTING"


class ObservationSource(str, PyEnum):
    VOICE = "VOICE"
    MANUAL = "MANUAL"


class EvidenceRecord(Base):
    __tablename__ = "evidence_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), nullable=False)
    checklist_item_id: Mapped[int] = mapped_column(
        ForeignKey("checklist_items.id"), nullable=False
    )
    source_type: Mapped[EvidenceSourceType] = mapped_column(
        SQLEnum(EvidenceSourceType), nullable=False
    )
    original_ref: Mapped[str] = mapped_column(String(1024), nullable=False)
    extracted_value: Mapped[Optional[str]] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    verification_status: Mapped[EvidenceVerificationStatus] = mapped_column(
        SQLEnum(EvidenceVerificationStatus),
        default=EvidenceVerificationStatus.UNVERIFIED,
    )
    file_path: Mapped[Optional[str]] = mapped_column(String(1024))
    quality_status: Mapped[Optional[str]] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now()
    )

    task: Mapped["Task"] = relationship(back_populates="evidence_records")
    checklist_item: Mapped["ChecklistItem"] = relationship(
        back_populates="evidence_records"
    )


class Observation(Base):
    __tablename__ = "observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), nullable=False)
    checklist_item_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("checklist_items.id"), nullable=True
    )
    original_transcript: Mapped[str] = mapped_column(Text, nullable=False)
    edited_text: Mapped[Optional[str]] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(16), default="en-US")
    source: Mapped[ObservationSource] = mapped_column(
        SQLEnum(ObservationSource), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now()
    )

    task: Mapped["Task"] = relationship(back_populates="observations")
    checklist_item: Mapped[Optional["ChecklistItem"]] = relationship(
        back_populates="observations"
    )
