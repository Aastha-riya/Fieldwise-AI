"""Demo scenario dispatcher — FIELDWISE AI."""
from __future__ import annotations

import importlib
import logging

from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class UnknownScenarioError(Exception):
    """Raised when an unrecognised scenario name is requested."""


SCENARIO_MAP: dict[str, str] = {
    "normal_completion": "backend.demo.scenarios.normal_completion",
    "poor_audio": "backend.demo.scenarios.poor_audio",
    "blurred_image": "backend.demo.scenarios.blurred_image",
    "missing_contradictory": "backend.demo.scenarios.missing_contradictory",
    "out_of_authority": "backend.demo.scenarios.out_of_authority",
}


async def seed_scenario(scenario_name: str, db: AsyncSession) -> dict:
    """Dispatch to the correct scenario loader.

    Returns {"task_id": int, "scenario": str, "message": str}.
    Raises UnknownScenarioError for unknown names.
    """
    if scenario_name not in SCENARIO_MAP:
        valid = ", ".join(SCENARIO_MAP.keys())
        raise UnknownScenarioError(
            f"Unknown scenario '{scenario_name}'. Valid scenarios: {valid}"
        )

    module = importlib.import_module(SCENARIO_MAP[scenario_name])
    logger.info("Seeding demo scenario: %s", scenario_name)
    result: dict = await module.seed(db)
    logger.info(
        "Demo scenario '%s' seeded — task_id=%s", scenario_name, result.get("task_id")
    )
    return result
