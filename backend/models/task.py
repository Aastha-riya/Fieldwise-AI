from __future__ import annotations

from datetime import datetime
from enum import Enum as PyEnum
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base

if TYPE_CHECKING:
    from backend.models.evidence import EvidenceRecord, Observation
    from backend.models.validation import ValidationResult, Contradiction
    from backend.models.agent import AgentEvent
    from backend.models.dossier import TaskDossier
    from backend.models.escalation import Escalation


class TaskStatus(str, PyEnum):
    CREATED = "CREATED"
    IN_PROGRESS = "IN_PROGRESS"
    NEEDS_EVIDENCE = "NEEDS_EVIDENCE"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    READY_FOR_REVIEW = "READY_FOR_REVIEW"
    COMPLETED = "COMPLETED"
    ESCALATED = "ESCALATED"


class ChecklistItemStatus(str, PyEnum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    NEEDS_EVIDENCE = "NEEDS_EVIDENCE"
    PASS = "PASS"
    FAIL = "FAIL"
    UNVERIFIED = "UNVERIFIED"


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[TaskStatus] = mapped_column(
        SQLEnum(TaskStatus), default=TaskStatus.CREATED, nullable=False
    )
    worker_id: Mapped[str] = mapped_column(String(255), nullable=False)
    task_pack_id: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), onupdate=func.now()
    )

    checklist_items: Mapped[List["ChecklistItem"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", lazy="selectin"
    )
    evidence_records: Mapped[List["EvidenceRecord"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", lazy="selectin"
    )
    agent_events: Mapped[List["AgentEvent"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", lazy="selectin"
    )
    validation_results: Mapped[List["ValidationResult"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", lazy="selectin"
    )
    contradictions: Mapped[List["Contradiction"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", lazy="selectin"
    )
    escalations: Mapped[List["Escalation"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", lazy="selectin"
    )
    dossiers: Mapped[List["TaskDossier"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", lazy="selectin"
    )
    observations: Mapped[List["Observation"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", lazy="selectin"
    )


class ChecklistItem(Base):
    __tablename__ = "checklist_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), nullable=False)
    item_key: Mapped[str] = mapped_column(String(255), nullable=False)
    label: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[ChecklistItemStatus] = mapped_column(
        SQLEnum(ChecklistItemStatus), default=ChecklistItemStatus.PENDING
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    task: Mapped["Task"] = relationship(back_populates="checklist_items")
    evidence_records: Mapped[List["EvidenceRecord"]] = relationship(
        back_populates="checklist_item", lazy="selectin"
    )
    observations: Mapped[List["Observation"]] = relationship(
        back_populates="checklist_item", lazy="selectin"
    )
    validation_results: Mapped[List["ValidationResult"]] = relationship(
        back_populates="checklist_item", lazy="selectin"
    )
