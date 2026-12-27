"""Integration tests for document upload endpoint (Req 6.1–6.4, 13.2, 13.3)."""
from __future__ import annotations

import io

import pytest


def _make_text_pdf(text: str = "shipment_reference: SHP-2024-00123\nexpected_package_count: 25") -> bytes:
    """Return a minimal text PDF embedding *text* using PyMuPDF fitz."""
    try:
        import fitz  # PyMuPDF

        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((72, 100), text, fontsize=11)
        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes
    except Exception:
        # Fallback: return a minimal valid-ish PDF stub
        return (
            b"%PDF-1.4\n"
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n"
            b"xref\n0 4\n"
            b"0000000000 65535 f\n"
            b"0000000009 00000 n\n"
            b"0000000058 00000 n\n"
            b"0000000115 00000 n\n"
            b"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF"
        )


async def _seed_task(test_client) -> int:
    r = await test_client.post(
        "/api/tasks",
        json={
            "task_pack_id": "inbound_inspection",
            "worker_id": "test_worker",
            "title": "Document Upload Test Task",
        },
    )
    assert r.status_code in (200, 201), r.text
    task_id = r.json()["id"]
    r2 = await test_client.post(f"/api/tasks/{task_id}/start")
    assert r2.status_code == 200, r2.text
    return task_id


@pytest.mark.asyncio
async def test_text_pdf_upload_returns_200(test_client):
    """A text PDF should be accepted and return an EvidenceRecord."""
    task_id = await _seed_task(test_client)
    pdf_bytes = _make_text_pdf("shipment_reference: SHP-TEST\nexpected_package_count: 10")

    response = await test_client.post(
        f"/api/tasks/{task_id}/evidence/documents",
        data={"checklist_item_key": "delivery_document"},
        files=[("file", ("delivery.pdf", io.BytesIO(pdf_bytes), "application/pdf"))],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] is not None
    assert body["source_type"] == "DOCUMENT"
    assert body["original_ref"] == "delivery.pdf"


@pytest.mark.asyncio
async def test_scanned_pdf_fallback_does_not_crash(test_client):
    """A scanned PDF (no extractable text) should trigger OCR fallback and still return 200."""
    task_id = await _seed_task(test_client)

    # Build a PDF that has a rendered image page instead of text
    # We create a valid small PDF with no text layer (just an empty page)
    try:
        import fitz
        doc = fitz.open()
        doc.new_page(width=595, height=842)  # blank page, no text
        blank_pdf = doc.tobytes()
        doc.close()
    except Exception:
        blank_pdf = _make_text_pdf("")

    response = await test_client.post(
        f"/api/tasks/{task_id}/evidence/documents",
        data={"checklist_item_key": "delivery_document"},
        files=[("file", ("scanned.pdf", io.BytesIO(blank_pdf), "application/pdf"))],
    )
    # Should succeed — OCR fallback must not cause a 500
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] is not None
    assert body["source_type"] == "DOCUMENT"


@pytest.mark.asyncio
async def test_wrong_mime_document_returns_400(test_client):
    """A file with wrong MIME type for documents → 400."""
    task_id = await _seed_task(test_client)
    text_data = b"not a valid document"

    response = await test_client.post(
        f"/api/tasks/{task_id}/evidence/documents",
        data={"checklist_item_key": "delivery_document"},
        files=[("file", ("note.txt", io.BytesIO(text_data), "text/plain"))],
    )
    assert response.status_code == 400, response.text
    detail = response.json()["detail"].lower()
    assert "type" in detail or "not permitted" in detail


@pytest.mark.asyncio
async def test_oversized_document_returns_400(test_client):
    """A document exceeding 50 MB → 400."""
    task_id = await _seed_task(test_client)
    oversized = b"X" * (51 * 1024 * 1024)

    response = await test_client.post(
        f"/api/tasks/{task_id}/evidence/documents",
        data={"checklist_item_key": "delivery_document"},
        files=[("file", ("huge.pdf", io.BytesIO(oversized), "application/pdf"))],
    )
    assert response.status_code == 400, response.text
    detail = response.json()["detail"].lower()
    assert "size" in detail or "mb" in detail or "exceeds" in detail
