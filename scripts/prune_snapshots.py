"""Explicit maintenance command for the 90-day parking observation retention policy.

Run with: python -m scripts.prune_snapshots
Schedule separately after validation; this module does not run during GIS polling.
"""

import asyncio
import logging
from datetime import UTC, datetime

from services.public_lots_service.services.forecast_training import prune_old_snapshots
from services.shared.database import SessionLocal

logger = logging.getLogger(__name__)


async def prune_once(now: datetime | None = None) -> int:
    """Delete old observations atomically and return the count removed."""
    async with SessionLocal.begin() as session:
        return await prune_old_snapshots(session, now or datetime.now(UTC))


async def main() -> None:
    deleted = await prune_once()
    logger.info("Pruned %s parking observations outside the 90-day window", deleted)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
