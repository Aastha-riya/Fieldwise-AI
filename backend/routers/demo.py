"""POST /api/demo/seed/{scenario}"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.demo.seeder import UnknownScenarioError, seed_scenario

logger = logging.getLogger(__name__)

router = APIRouter(tags=["demo"])


@router.post(
    "/demo/seed/{scenario}",
    summary="Load demo seed data for a named scenario",
)
async def seed_demo_scenario(
    scenario: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Seed the database with data for a named demo scenario.

    Valid scenario names: normal_completion, poor_audio, blurred_image,
    missing_contradictory, out_of_authority.

    Returns a dict with keys: task_id, scenario, message.
    """
    try:
        result = await seed_scenario(scenario, db)
        return result
    except UnknownScenarioError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
