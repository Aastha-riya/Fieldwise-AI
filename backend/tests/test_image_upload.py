"""Integration tests for image upload endpoint (Req 5.1, 5.3, 13.2, 13.3)."""
from __future__ import annotations

import io

import pytest
import pytest_asyncio
from sqlalchemy import select

from backend.models.evidence import EvidenceRecord


def _make_minimal_jpeg(width: int = 100, height: int = 100) -> bytes:
    """Return a valid JPEG image of *width* × *height* pixels (white)."""
    from PIL import Image as PILImage

    img = PILImage.new("RGB", (width, height), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


async def _seed_task(test_client) -> int:
    """Create a task via the API and start it. Returns task_id."""
    r = await test_client.post(
        "/api/tasks",
        json={
            "task_pack_id": "inbound_inspection",
            "worker_id": "test_worker",
            "title": "Image Upload Test Task",
        },
    )
    assert r.status_code in (200, 201), r.text
    task_id = r.json()["id"]

    r2 = await test_client.post(f"/api/tasks/{task_id}/start")
    assert r2.status_code == 200, r2.text
    return task_id


@pytest.mark.asyncio
async def test_valid_jpeg_creates_evidence_record(test_client, db_session):
    """Valid JPEG under 20 MB → 200, EvidenceRecord created with quality_status set."""
    task_id = await _seed_task(test_client)
    jpeg_bytes = _make_minimal_jpeg(200, 200)

    response = await test_client.post(
        f"/api/tasks/{task_id}/evidence/images",
        data={"checklist_item_key": "label_photograph"},
        files=[("files", ("label.jpg", io.BytesIO(jpeg_bytes), "image/jpeg"))],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body, list)
    assert len(body) == 1
    item = body[0]
    assert item["quality_status"] in ("ACCEPTABLE", "BLURRED")
    assert item["evidence_record_id"] is not None
    assert item["checklist_item_key"] == "label_photograph"

    # Verify the EvidenceRecord exists in the database
    result = await db_session.execute(
        select(EvidenceRecord).where(
            EvidenceRecord.id == item["evidence_record_id"]
        )
    )
    record = result.scalars().first()
    assert record is not None
    assert record.quality_status in ("ACCEPTABLE", "BLURRED")


@pytest.mark.asyncio
async def test_image_over_20mb_returns_400(test_client):
    """File > 20 MB → 400 with descriptive error."""
    task_id = await _seed_task(test_client)
    # Build > 20 MB payload
    oversized = b"X" * (21 * 1024 * 1024)

    response = await test_client.post(
        f"/api/tasks/{task_id}/evidence/images",
        data={"checklist_item_key": "label_photograph"},
        files=[("files", ("big.jpg", io.BytesIO(oversized), "image/jpeg"))],
    )
    assert response.status_code == 400, response.text
    detail = response.json()["detail"].lower()
    assert "size" in detail or "mb" in detail or "exceeds" in detail


@pytest.mark.asyncio
async def test_wrong_mime_type_returns_400(test_client):
    """Wrong MIME type (text/plain) → 400 with descriptive error."""
    task_id = await _seed_task(test_client)
    text_data = b"this is not an image"

    response = await test_client.post(
        f"/api/tasks/{task_id}/evidence/images",
        data={"checklist_item_key": "label_photograph"},
        files=[("files", ("note.txt", io.BytesIO(text_data), "text/plain"))],
    )
    assert response.status_code == 400, response.text
    detail = response.json()["detail"].lower()
    assert "type" in detail or "mime" in detail or "not permitted" in detail


@pytest.mark.asyncio
async def test_multiple_images_all_accepted(test_client):
    """Up to 10 images should be accepted in a single submission."""
    task_id = await _seed_task(test_client)
    jpeg_bytes = _make_minimal_jpeg(50, 50)

    files = [
        ("files", (f"img_{i}.jpg", io.BytesIO(jpeg_bytes), "image/jpeg"))
        for i in range(3)
    ]
    response = await test_client.post(
        f"/api/tasks/{task_id}/evidence/images",
        data={"checklist_item_key": "label_photograph"},
        files=files,
    )
    assert response.status_code == 200, response.text
    assert len(response.json()) == 3
