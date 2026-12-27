"""End-to-end validation workflow tests (Req 8.1, 2.5, 15.1, 15.4)."""
from __future__ import annotations

import pytest
from sqlalchemy import select

from backend.demo.seeder import seed_scenario
from backend.models.task import Task, TaskStatus
from backend.models.validation import ValidationResult, ValidationStatus


@pytest.mark.asyncio
async def test_normal_completion_all_pass_ready_for_review(db_session, test_client):
    """normal_completion seed → validate → all PASS → task READY_FOR_REVIEW."""
    result = await seed_scenario("normal_completion", db_session)
    await db_session.commit()
    task_id = result["task_id"]

    response = await test_client.post(f"/api/tasks/{task_id}/validate")
    assert response.status_code == 200, response.text
    validation_results = response.json()

    # Every result should be PASS
    statuses = [r["status"] for r in validation_results]
    assert len(statuses) > 0, "Expected at least one validation result"
    assert all(s == "PASS" for s in statuses), f"Non-PASS results found: {statuses}"

    # Task should be in READY_FOR_REVIEW
    task_response = await test_client.get(f"/api/tasks/{task_id}")
    assert task_response.status_code == 200, task_response.text
    assert task_response.json()["status"] == "READY_FOR_REVIEW"


@pytest.mark.asyncio
async def test_missing_contradictory_has_fail_results(db_session, test_client):
    """missing_contradictory seed → validate → at least one FAIL result."""
    result = await seed_scenario("missing_contradictory", db_session)
    await db_session.commit()
    task_id = result["task_id"]

    response = await test_client.post(f"/api/tasks/{task_id}/validate")
    assert response.status_code == 200, response.text
    validation_results = response.json()

    statuses = [r["status"] for r in validation_results]
    assert "FAIL" in statuses, f"Expected at least one FAIL in {statuses}"


@pytest.mark.asyncio
async def test_validate_nonexistent_task_returns_404(test_client):
    """Validating a non-existent task should return 404."""
    response = await test_client.post("/api/tasks/99999/validate")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_validation_results_have_deterministic_flag(db_session, test_client):
    """All validation results should be DETERMINISTIC (not LLM-driven)."""
    result = await seed_scenario("normal_completion", db_session)
    await db_session.commit()
    task_id = result["task_id"]

    response = await test_client.post(f"/api/tasks/{task_id}/validate")
    assert response.status_code == 200, response.text
    for r in response.json():
        assert r["determined_by"] == "DETERMINISTIC"


@pytest.mark.asyncio
async def test_missing_contradictory_has_contradiction_records(db_session, test_client):
    """missing_contradictory seed creates at least one Contradiction record."""
    result = await seed_scenario("missing_contradictory", db_session)
    await db_session.commit()
    task_id = result["task_id"]

    response = await test_client.get(f"/api/tasks/{task_id}/contradictions")
    assert response.status_code == 200, response.text
    contradictions = response.json()
    assert len(contradictions) >= 1, "Expected at least one Contradiction"
    assert any(c["field_name"] == "observed_package_count" for c in contradictions)
