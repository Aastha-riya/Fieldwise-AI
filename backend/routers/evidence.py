from __future__ import annotations

import asyncio
import base64
import logging
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agent.tools import (
    analyse_uploaded_image,
    emit_agent_event,
    extract_document_fields,
    update_checklist_item,
)
from backend.config import get_settings
from backend.database import AsyncSessionLocal, get_db
from backend.models.evidence import (
    EvidenceRecord,
    EvidenceSourceType,
    EvidenceVerificationStatus,
)
from backend.models.task import ChecklistItem, ChecklistItemStatus, Task
from backend.processing.blur_detection import detect_blur
from backend.processing.document_extraction import (
    save_document,
    validate_document_file,
)
from backend.processing.image_analysis import (
    FileValidationError,
    _resolve_within_base,
    save_image,
    validate_image_file,
)
from backend.schemas.evidence import EvidenceRecordResponse, ImageUploadResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["evidence"])

# Keep references to background tasks so they are not garbage-collected mid-run
_background_tasks: set[asyncio.Task] = set()


async def _read_upload_capped(upload_file: UploadFile, max_mb: int) -> bytes:
    """Read an upload up to max_mb + 1 bytes to prevent unbounded memory usage."""
    max_bytes = max_mb * 1024 * 1024
    chunks: list[bytes] = []
    total = 0
    chunk_size = 1024 * 1024  # 1 MiB
    while True:
        chunk = await upload_file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        chunks.append(chunk)
        if total > max_bytes:
            return b"".join(chunks)
    return b"".join(chunks)


async def _bg_analyse_image(
    task_id: int,
    evidence_record_id: int,
    image_b64: str,
    checklist_item_key: str,
) -> None:
    """Run vision analysis with its own DB session (never reuse request session)."""
    try:
        async with AsyncSessionLocal() as bg_db:
            await analyse_uploaded_image(
                bg_db, task_id, evidence_record_id, image_b64, checklist_item_key
            )
            await bg_db.commit()
    except Exception as exc:
        logger.warning("Background image analysis failed for task %s: %s", task_id, exc)


async def _bg_extract_document(
    task_id: int,
    evidence_record_id: int,
    file_path: str,
    checklist_item_key: str,
) -> None:
    """Run document field extraction with its own DB session."""
    try:
        async with AsyncSessionLocal() as bg_db:
            await extract_document_fields(
                bg_db, task_id, evidence_record_id, file_path, checklist_item_key
            )
            await bg_db.commit()
    except Exception as exc:
        logger.warning("Background document extraction failed for task %s: %s", task_id, exc)


def _schedule_background(coro) -> None:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


@router.post("/tasks/{task_id}/evidence/images", response_model=List[ImageUploadResponse])
async def upload_images(
    task_id: int,
    checklist_item_key: str = Form(...),
    files: List[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    if len(files) > 10:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum 10 images per submission. {len(files)} files were provided.",
        )

    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    ci_result = await db.execute(
        select(ChecklistItem).where(
            ChecklistItem.task_id == task_id,
            ChecklistItem.item_key == checklist_item_key,
        )
    )
    ci = ci_result.scalars().first()
    if not ci:
        raise HTTPException(
            status_code=404,
            detail=f"Checklist item '{checklist_item_key}' not found",
        )

    responses = []
    for upload_file in files:
        content = await _read_upload_capped(upload_file, settings.MAX_IMAGE_SIZE_MB)

        # Validate file (size, MIME, extension, magic bytes)
        try:
            validate_image_file(
                content_type=upload_file.content_type or "application/octet-stream",
                filename=upload_file.filename or "upload",
                size_bytes=len(content),
                max_mb=settings.MAX_IMAGE_SIZE_MB,
                file_bytes=content,
            )
        except FileValidationError as e:
            raise HTTPException(status_code=400, detail=str(e))

        # Blur detection
        blur_result = detect_blur(content)
        quality_status = blur_result["quality_status"]

        # Create evidence record
        record = EvidenceRecord(
            task_id=task_id,
            checklist_item_id=ci.id,
            source_type=EvidenceSourceType.IMAGE,
            original_ref=Path(upload_file.filename or "image").name,
            confidence=0.0,
            verification_status=EvidenceVerificationStatus.UNVERIFIED,
            quality_status=quality_status,
        )
        db.add(record)
        await db.flush()

        # Save file
        file_path = save_image(
            content,
            task_id,
            record.id,
            upload_file.filename or "image",
            settings.UPLOAD_BASE_DIR,
        )
        record.file_path = file_path
        db.add(record)
        await db.flush()

        action = None
        if quality_status == "BLURRED":
            await update_checklist_item(
                db, task_id, checklist_item_key, ChecklistItemStatus.NEEDS_EVIDENCE
            )
            action = (
                "Image is blurred. Please retake the photograph "
                "with better lighting and focus."
            )
            await emit_agent_event(
                db,
                task_id,
                "IMAGE_BLUR_DETECTED",
                f"Blurred image uploaded for '{checklist_item_key}' "
                f"(variance={blur_result['laplacian_variance']})",
                input_params={
                    "checklist_item_key": checklist_item_key,
                    "variance": blur_result["laplacian_variance"],
                },
            )
        else:
            # Schedule async image analysis with its own DB session after commit
            image_b64 = base64.b64encode(content).decode("utf-8")
            _schedule_background(
                _bg_analyse_image(
                    task_id, record.id, image_b64, checklist_item_key
                )
            )

        responses.append(
            ImageUploadResponse(
                evidence_record_id=record.id,
                quality_status=quality_status,
                laplacian_variance=blur_result["laplacian_variance"],
                confidence=record.confidence,
                checklist_item_key=checklist_item_key,
                action=action,
            )
        )

    await db.commit()
    return responses


@router.post(
    "/tasks/{task_id}/evidence/documents", response_model=EvidenceRecordResponse
)
async def upload_document(
    task_id: int,
    checklist_item_key: str = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    content = await _read_upload_capped(file, settings.MAX_DOC_SIZE_MB)

    try:
        validate_document_file(
            content_type=file.content_type or "application/octet-stream",
            filename=file.filename or "document",
            size_bytes=len(content),
            max_mb=settings.MAX_DOC_SIZE_MB,
            file_bytes=content,
        )
    except FileValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))

    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalars().first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    ci_result = await db.execute(
        select(ChecklistItem).where(
            ChecklistItem.task_id == task_id,
            ChecklistItem.item_key == checklist_item_key,
        )
    )
    ci = ci_result.scalars().first()
    if not ci:
        raise HTTPException(
            status_code=404,
            detail=f"Checklist item '{checklist_item_key}' not found",
        )

    record = EvidenceRecord(
        task_id=task_id,
        checklist_item_id=ci.id,
        source_type=EvidenceSourceType.DOCUMENT,
        original_ref=Path(file.filename or "document").name,
        confidence=0.0,
        verification_status=EvidenceVerificationStatus.UNVERIFIED,
    )
    db.add(record)
    await db.flush()

    file_path = save_document(
        content,
        task_id,
        record.id,
        file.filename or "document",
        settings.UPLOAD_BASE_DIR,
    )
    record.file_path = file_path
    db.add(record)
    await db.flush()
    await db.commit()
    await db.refresh(record)

    # Extract document fields asynchronously using an isolated DB session
    _schedule_background(
        _bg_extract_document(
            task_id, record.id, file_path, checklist_item_key
        )
    )

    return record


@router.get("/tasks/{task_id}/evidence/{evidence_id}/file")
async def download_evidence_file(
    task_id: int,
    evidence_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Safely serve an uploaded evidence image/document strictly inside UPLOAD_BASE_DIR."""
    result = await db.execute(
        select(EvidenceRecord).where(
            EvidenceRecord.id == evidence_id,
            EvidenceRecord.task_id == task_id,
        )
    )
    record = result.scalars().first()
    if not record or not record.file_path:
        raise HTTPException(status_code=404, detail="Evidence file not found")

    settings = get_settings()
    try:
        safe_path = _resolve_within_base(
            Path(settings.UPLOAD_BASE_DIR), Path(record.file_path)
        )
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")

    if not safe_path.is_file():
        raise HTTPException(status_code=404, detail="Evidence file missing from disk")

    return FileResponse(
        path=str(safe_path),
        filename=safe_path.name,
        headers={"X-Content-Type-Options": "nosniff"},
    )
