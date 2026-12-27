"""Dossier generation tests (Req 9.1, 9.4, 13.1)."""
from __future__ import annotations

import os

import pytest

from backend.demo.seeder import seed_scenario


@pytest.mark.asyncio
async def test_dossier_pdf_created_on_disk(db_session, test_client, tmp_path):
    """Generate dossier for normal_completion → PDF file must exist on disk."""
    # Seed scenario
    result = await seed_scenario("normal_completion", db_session)
    await db_session.commit()
    task_id = result["task_id"]

    # Override UPLOAD_BASE_DIR to tmp_path so we can inspect output
    from backend.config import get_settings
    get_settings.cache_clear()
    orig_dir = os.environ.get("UPLOAD_BASE_DIR")
    os.environ["UPLOAD_BASE_DIR"] = str(tmp_path)
    get_settings.cache_clear()

    try:
        response = await test_client.post(f"/api/tasks/{task_id}/dossier")
        assert response.status_code == 200, response.text
        body = response.json()
        assert "download_url" in body
        assert "dossier_id" in body

        # Find PDF files under tmp_path
        pdf_files = list(tmp_path.rglob("*.pdf"))
        assert len(pdf_files) >= 1, f"No PDF found under {tmp_path}"
        pdf_path = pdf_files[0]
        assert pdf_path.stat().st_size > 0, "PDF file is empty"
    finally:
        if orig_dir is not None:
            os.environ["UPLOAD_BASE_DIR"] = orig_dir
        else:
            os.environ.pop("UPLOAD_BASE_DIR", None)
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_dossier_download_url_valid(db_session, test_client, tmp_path):
    """Download URL returned by dossier creation must return 200 application/pdf."""
    result = await seed_scenario("normal_completion", db_session)
    await db_session.commit()
    task_id = result["task_id"]

    from backend.config import get_settings
    get_settings.cache_clear()
    orig_dir = os.environ.get("UPLOAD_BASE_DIR")
    os.environ["UPLOAD_BASE_DIR"] = str(tmp_path)
    get_settings.cache_clear()

    try:
        create_resp = await test_client.post(f"/api/tasks/{task_id}/dossier")
        assert create_resp.status_code == 200, create_resp.text

        # Strip the /api prefix — test_client uses /api prefix from the router
        download_url = create_resp.json()["download_url"]
        # download_url is like "/api/tasks/{id}/dossier/download"
        dl_resp = await test_client.get(download_url)
        assert dl_resp.status_code == 200, dl_resp.text
        assert "application/pdf" in dl_resp.headers.get("content-type", "")
    finally:
        if orig_dir is not None:
            os.environ["UPLOAD_BASE_DIR"] = orig_dir
        else:
            os.environ.pop("UPLOAD_BASE_DIR", None)
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_dossier_does_not_contain_api_key(db_session, test_client, tmp_path):
    """GROQ_API_KEY value must not appear in the generated PDF bytes (Req 13.1)."""
    result = await seed_scenario("normal_completion", db_session)
    await db_session.commit()
    task_id = result["task_id"]

    from backend.config import get_settings
    get_settings.cache_clear()
    orig_dir = os.environ.get("UPLOAD_BASE_DIR")
    os.environ["UPLOAD_BASE_DIR"] = str(tmp_path)
    get_settings.cache_clear()

    try:
        create_resp = await test_client.post(f"/api/tasks/{task_id}/dossier")
        assert create_resp.status_code == 200, create_resp.text

        # Find the PDF
        pdf_files = list(tmp_path.rglob("*.pdf"))
        assert pdf_files, "No PDF generated"
        pdf_bytes = pdf_files[0].read_bytes()

        # Read the actual API key value used (may be dummy in tests)
        api_key = os.environ.get("GROQ_API_KEY", "")
        if api_key and api_key != "test-dummy-key-not-real":
            assert api_key.encode() not in pdf_bytes, (
                "GROQ_API_KEY appears in PDF content — security violation"
            )
        # Even the dummy key must not appear
        assert b"test-dummy-key-not-real" not in pdf_bytes
    finally:
        if orig_dir is not None:
            os.environ["UPLOAD_BASE_DIR"] = orig_dir
        else:
            os.environ.pop("UPLOAD_BASE_DIR", None)
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_dossier_requires_ready_for_review_status(db_session, test_client):
    """Dossier generation on a task not in READY_FOR_REVIEW should return 409."""
    # Seed a task that is NEEDS_EVIDENCE (blurred_image)
    result = await seed_scenario("blurred_image", db_session)
    await db_session.commit()
    task_id = result["task_id"]

    response = await test_client.post(f"/api/tasks/{task_id}/dossier")
    assert response.status_code == 409, response.text
