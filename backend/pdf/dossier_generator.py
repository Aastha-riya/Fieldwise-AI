"""PDF TaskDossier generator for FIELDWISE AI.

Uses ReportLab to produce a structured, multi-section PDF report
suitable for supervisor review. The generated file is persisted under
uploads/dossiers/{task_id}/.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import TYPE_CHECKING, Optional
from xml.sax.saxutils import escape as xml_escape

from backend.models.evidence import EvidenceVerificationStatus
from backend.models.task import ChecklistItemStatus, TaskStatus
from backend.models.validation import ValidationStatus

if TYPE_CHECKING:
    from backend.models.task import Task

logger = logging.getLogger(__name__)

# ReportLab imports — wrapped so the module still loads if reportlab is missing
try:
    from reportlab.lib import colors
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        HRFlowable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    _REPORTLAB_AVAILABLE = True
except ImportError:  # pragma: no cover
    _REPORTLAB_AVAILABLE = False
    logger.warning("ReportLab not installed — PDF generation will fail at runtime")

# ---------------------------------------------------------------------------
# Disclaimer text (Req 9.3)
# ---------------------------------------------------------------------------
_DISCLAIMER = (
    "PRELIMINARY DOSSIER — This document does not constitute professional "
    "certification, safety approval, or legal authorisation. "
    "All conclusions require human review and authorisation."
)

# Words that must never appear in the Review Recommendation (Req 10.4)
_FORBIDDEN_WORDS = ("certif", "comply", "regulat", "legal", "authoris", "approv")


def _assert_recommendation_clean(text: str) -> None:
    """Raise ValueError if the recommendation text contains forbidden words."""
    lowered = text.lower()
    for word in _FORBIDDEN_WORDS:
        if word in lowered:
            raise ValueError(
                f"Review Recommendation contains forbidden term '{word}': {text!r}"
            )


def _esc(val: Optional[str]) -> str:
    """Safely XML-escape dynamic text before inserting into ReportLab Paragraph()."""
    if val is None:
        return "\u2014"
    return xml_escape(str(val))


def _trunc(val: Optional[str], n: int = 80) -> str:
    """Truncate *val* to *n* characters, appending … if truncated."""
    if val is None:
        return "\u2014"
    text = str(val)
    return text if len(text) <= n else text[:n] + "\u2026"


def _fmt_dt(dt) -> str:
    """Format a datetime to a readable UTC string, or return an em-dash."""
    if dt is None:
        return "\u2014"
    try:
        return dt.strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return str(dt)


def _compute_missing_evidence(task: "Task") -> list[dict]:
    """Return checklist items that are missing acceptable evidence.

    An item counts as missing when:
      - its status is NEEDS_EVIDENCE, OR
      - it is mandatory AND has no EvidenceRecord with verification_status
        in {VERIFIED, UNVERIFIED}.
    """
    acceptable = {EvidenceVerificationStatus.VERIFIED, EvidenceVerificationStatus.UNVERIFIED}
    seen_ids: set[int] = set()
    missing: list[dict] = []

    for item in task.checklist_items:
        if item.id in seen_ids:
            continue

        needs_evidence_status = item.status == ChecklistItemStatus.NEEDS_EVIDENCE
        has_acceptable = any(
            er.verification_status in acceptable for er in item.evidence_records
        )

        if needs_evidence_status or (item.mandatory and not has_acceptable):
            seen_ids.add(item.id)
            missing.append(
                {
                    "item_key": item.item_key,
                    "label": item.label,
                    "evidence_type": item.evidence_type,
                    "mandatory": item.mandatory,
                }
            )

    return missing


async def generate_dossier(
    task: "Task",
    upload_base_dir: str = "./uploads",
) -> str:
    """Generate a PDF dossier for the given Task and persist it to disk.

    Args:
        task: Fully-loaded Task ORM object (with all relationships populated:
              checklist_items, evidence_records, observations, validation_results,
              contradictions, escalations).
        upload_base_dir: Root directory for all uploads.

    Returns:
        Absolute (or relative-from-cwd) file path of the generated PDF.

    Raises:
        ValueError: if the task status is not READY_FOR_REVIEW or ESCALATED.
    """
    if not _REPORTLAB_AVAILABLE:
        raise RuntimeError(
            "ReportLab is not installed. Install it with: pip install reportlab"
        )

    if task.status not in (TaskStatus.READY_FOR_REVIEW, TaskStatus.ESCALATED):
        raise ValueError(
            f"Cannot generate dossier for task {task.id}: "
            f"status is {task.status.value!r}, expected READY_FOR_REVIEW or ESCALATED."
        )

    # ------------------------------------------------------------------
    # Derive computed collections from pre-loaded relationships
    # ------------------------------------------------------------------
    checklist_items = sorted(task.checklist_items, key=lambda ci: ci.order_index)
    observations = task.observations
    evidence_records = task.evidence_records
    validation_results = task.validation_results
    contradictions = task.contradictions
    escalations = task.escalations

    ci_map = {ci.id: ci for ci in checklist_items}
    missing_evidence = _compute_missing_evidence(task)

    # ------------------------------------------------------------------
    # Output path  —  {upload_base_dir}/dossiers/{task_id}/dossier_{epoch}.pdf
    # ------------------------------------------------------------------
    epoch = int(time.time())
    dest_dir = Path(upload_base_dir) / "dossiers" / str(task.id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    output_path = dest_dir / f"dossier_{epoch}.pdf"

    # ------------------------------------------------------------------
    # Styles
    # ------------------------------------------------------------------
    styles = getSampleStyleSheet()
    navy = HexColor("#0f172a")
    amber = HexColor("#92400e")
    amber_bg = HexColor("#fef3c7")
    white = colors.white
    slate = HexColor("#94a3b8")
    teal = HexColor("#14b8a6")

    title_style = ParagraphStyle(
        "FwTitle",
        parent=styles["Title"],
        textColor=navy,
        fontSize=20,
        spaceAfter=4,
    )
    section_style = ParagraphStyle(
        "FwSection",
        parent=styles["Heading2"],
        textColor=white,
        backColor=navy,
        fontSize=11,
        spaceBefore=10,
        spaceAfter=4,
        leftIndent=4,
        rightIndent=4,
    )
    body_style = ParagraphStyle(
        "FwBody",
        parent=styles["Normal"],
        fontSize=9,
        spaceAfter=3,
    )
    footer_style = ParagraphStyle(
        "FwFooter",
        parent=styles["Normal"],
        fontSize=7,
        textColor=slate,
    )
    disclaimer_body_style = ParagraphStyle(
        "FwDisclaimerBody",
        parent=styles["Normal"],
        textColor=amber,
        fontSize=10,
        leading=15,
    )

    # Shared table style: dark header, alternating body rows
    _TABLE_STYLE = [
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#334155")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [HexColor("#f8fafc"), white]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]

    page_width = A4[0] - 4 * cm  # usable width with 2 cm margins each side

    story = []

    # ==================================================================
    # Page 1 — Disclaimer banner  (Req 9.3)
    # ==================================================================
    story.append(Paragraph("FIELDWISE AI", title_style))
    story.append(Paragraph("Task Completion Dossier", styles["Heading3"]))
    story.append(Spacer(1, 0.3 * cm))

    # Prominent amber-background disclaimer table
    disclaimer_table = Table(
        [[Paragraph(_DISCLAIMER, disclaimer_body_style)]],
        colWidths=[page_width],
    )
    disclaimer_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), amber_bg),
                ("BOX", (0, 0), (-1, -1), 2, amber),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(disclaimer_table)
    story.append(Spacer(1, 0.4 * cm))
    story.append(HRFlowable(width="100%", thickness=1, color=teal))
    story.append(Spacer(1, 0.3 * cm))

    # ==================================================================
    # Section 1 — Task Metadata  (Req 9.2)
    # ==================================================================
    story.append(Paragraph("1. Task Metadata", section_style))
    meta_data = [
        ["Field", "Value"],
        ["Task ID", str(task.id)],
        ["Title", task.title or "\u2014"],
        ["Task Pack ID", task.task_pack_id],
        ["Worker ID", task.worker_id],
        ["Status", task.status.value],
        ["Created At", _fmt_dt(task.created_at)],
        ["Updated At", _fmt_dt(task.updated_at)],
    ]
    meta_table = Table(meta_data, colWidths=[3.5 * cm, page_width - 3.5 * cm])
    meta_table.setStyle(TableStyle(_TABLE_STYLE))
    story.append(meta_table)
    story.append(Spacer(1, 0.3 * cm))

    # ==================================================================
    # Section 2 — Worker Observations  (Req 9.2)
    # ==================================================================
    story.append(Paragraph("2. Worker Observations", section_style))
    if observations:
        obs_data = [["ID", "Source", "Language", "Original Transcript", "Edited Text", "Recorded At"]]
        for obs in observations:
            edited = (
                obs.edited_text
                if obs.edited_text and obs.edited_text != obs.original_transcript
                else "\u2014"
            )
            obs_data.append(
                [
                    str(obs.id),
                    obs.source.value,
                    obs.language or "en-US",
                    _trunc(obs.original_transcript, 60),
                    _trunc(edited, 60),
                    _fmt_dt(obs.created_at),
                ]
            )
        obs_table = Table(
            obs_data,
            colWidths=[0.8 * cm, 1.6 * cm, 1.6 * cm, 4.5 * cm, 4.5 * cm, 2.5 * cm],
        )
        obs_table.setStyle(TableStyle(_TABLE_STYLE))
        story.append(obs_table)
    else:
        story.append(Paragraph("No observations recorded.", body_style))
    story.append(Spacer(1, 0.3 * cm))

    # ==================================================================
    # Section 3 — Checklist Completion  (Req 9.2)
    # ==================================================================
    story.append(Paragraph("3. Checklist Completion", section_style))
    if checklist_items:
        ci_data = [["#", "Key", "Label", "Mandatory", "Evidence Type", "Status"]]
        for idx, ci in enumerate(checklist_items, 1):
            ci_data.append(
                [
                    str(idx),
                    ci.item_key,
                    _trunc(ci.label, 45),
                    "Yes" if ci.mandatory else "No",
                    ci.evidence_type,
                    ci.status.value,
                ]
            )
        ci_table = Table(
            ci_data,
            colWidths=[0.6 * cm, 2.5 * cm, 5.5 * cm, 1.8 * cm, 2.5 * cm, 2.6 * cm],
        )
        ci_table.setStyle(TableStyle(_TABLE_STYLE))
        story.append(ci_table)
    else:
        story.append(Paragraph("No checklist items found.", body_style))
    story.append(Spacer(1, 0.3 * cm))

    # ==================================================================
    # Section 4 — Evidence Register  (Req 9.2)
    # ==================================================================
    story.append(Paragraph("4. Evidence Register", section_style))
    if evidence_records:
        er_data = [
            ["Evidence ID", "Checklist Item", "Source Type", "Reference", "Extracted Value", "Confidence", "Verification Status"]
        ]
        for er in evidence_records:
            item_key = ci_map[er.checklist_item_id].item_key if er.checklist_item_id in ci_map else str(er.checklist_item_id)
            er_data.append(
                [
                    str(er.id),
                    item_key,
                    er.source_type.value,
                    _trunc(er.original_ref, 28),
                    _trunc(er.extracted_value, 80),
                    f"{er.confidence:.2f}",
                    er.verification_status.value,
                ]
            )
        er_table = Table(
            er_data,
            colWidths=[1.5 * cm, 2.2 * cm, 1.8 * cm, 3.0 * cm, 4.5 * cm, 1.5 * cm, 2.5 * cm],
        )
        er_table.setStyle(TableStyle(_TABLE_STYLE))
        story.append(er_table)
    else:
        story.append(Paragraph("No evidence records.", body_style))
    story.append(Spacer(1, 0.3 * cm))

    # ==================================================================
    # Section 5 — Missing Evidence  (Req 9.2)
    # ==================================================================
    story.append(Paragraph("5. Missing Evidence", section_style))
    if missing_evidence:
        for m in missing_evidence:
            mandatory_tag = " (mandatory)" if m["mandatory"] else ""
            story.append(
                Paragraph(
                    f"\u2022 <b>{_esc(m['label'])}</b> [{_esc(m['item_key'])}]{mandatory_tag}"
                    f" \u2014 required evidence type: {_esc(m['evidence_type'])}",
                    body_style,
                )
            )
    else:
        story.append(Paragraph("No missing evidence items.", body_style))
    story.append(Spacer(1, 0.3 * cm))

    # ==================================================================
    # Section 6 — Contradictions  (Req 9.2)
    # ==================================================================
    story.append(Paragraph("6. Contradictions", section_style))
    if contradictions:
        c_data = [["Field Name", "Value 1 (Source Type 1)", "Value 2 (Source Type 2)", "Resolved"]]
        for c in contradictions:
            c_data.append(
                [
                    c.field_name,
                    f"{_trunc(c.value_1, 28)} ({c.source_type_1.value})",
                    f"{_trunc(c.value_2, 28)} ({c.source_type_2.value})",
                    "Yes" if c.resolved else "No",
                ]
            )
        c_table = Table(
            c_data,
            colWidths=[2.8 * cm, 5.1 * cm, 5.1 * cm, 2.0 * cm],
        )
        c_table.setStyle(TableStyle(_TABLE_STYLE))
        story.append(c_table)
    else:
        story.append(Paragraph("No contradictions detected.", body_style))
    story.append(Spacer(1, 0.3 * cm))

    # ==================================================================
    # Section 7 — Validation Results  (Req 9.2)
    # ==================================================================
    story.append(Paragraph("7. Validation Results", section_style))
    if validation_results:
        vr_data = [["Checklist Item", "Status", "Rule ID", "Determined By", "Reason"]]
        for vr in validation_results:
            ci = ci_map.get(vr.checklist_item_id)
            item_key = ci.item_key if ci else str(vr.checklist_item_id)
            vr_data.append(
                [
                    item_key,
                    vr.status.value,
                    vr.rule_id or "\u2014",
                    vr.determined_by.value,
                    _trunc(vr.reason, 55),
                ]
            )
        vr_table = Table(
            vr_data,
            colWidths=[2.8 * cm, 1.5 * cm, 2.8 * cm, 3.4 * cm, 5.0 * cm],
        )
        vr_table.setStyle(TableStyle(_TABLE_STYLE))
        story.append(vr_table)
    else:
        story.append(Paragraph("No validation results recorded.", body_style))
    story.append(Spacer(1, 0.3 * cm))

    # ==================================================================
    # Section 8 — Escalation  (Req 9.2, only if present)
    # ==================================================================
    if escalations:
        story.append(Paragraph("8. Escalation", section_style))
        for esc in escalations:
            story.append(Paragraph(f"<b>Escalation ID:</b> {_esc(str(esc.id))}", body_style))
            story.append(Paragraph(f"<b>Category:</b> {_esc(esc.category)}", body_style))
            story.append(Paragraph(f"<b>Reason:</b> {_esc(_trunc(esc.reason, 300))}", body_style))
            story.append(Paragraph(f"<b>Created At:</b> {_esc(_fmt_dt(esc.created_at))}", body_style))
            story.append(Spacer(1, 0.2 * cm))
        story.append(Spacer(1, 0.1 * cm))

    # ==================================================================
    # Section 9 — Review Recommendation  (Req 9.2, 10.4)
    # ==================================================================
    story.append(Paragraph("9. Review Recommendation", section_style))

    all_pass = all(vr.status == ValidationStatus.PASS for vr in validation_results) if validation_results else True

    if task.status == TaskStatus.READY_FOR_REVIEW and all_pass:
        recommendation = (
            "All mandatory checklist items have passed validation. "
            "This dossier is ready for supervisor review."
        )
    elif task.status == TaskStatus.ESCALATED:
        recommendation = (
            "This task has been escalated for expert review. "
            "See escalation details above."
        )
    else:
        recommendation = "Review required: outstanding items remain."

    # Defensive check — must never contain forbidden words (Req 10.4)
    _assert_recommendation_clean(recommendation)

    story.append(Paragraph(recommendation, body_style))
    story.append(Spacer(1, 0.5 * cm))
    story.append(HRFlowable(width="100%", thickness=1, color=teal))
    story.append(Spacer(1, 0.2 * cm))
    story.append(
        Paragraph(
            "Generated by FIELDWISE AI \u00b7 Preliminary document \u00b7 Human review required",
            footer_style,
        )
    )

    # ==================================================================
    # Build PDF
    # ==================================================================
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    doc.build(story)

    logger.info("Dossier PDF generated: %s", output_path)
    return str(output_path.resolve())
