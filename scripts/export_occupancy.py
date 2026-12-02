"""Export historical occupancy observations without mutating the database.

The default output is a deterministic, gzip-compressed CSV plus a JSON manifest
recording the query window and source filter. Parquet is intentionally optional:
CSV keeps this read-only export usable in the base application environment.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import gzip
import json
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select

from services.shared.database import SessionLocal
from services.shared.models import OccupancySnapshot

FIELDS = (
    "id",
    "lot_id",
    "observed_at",
    "fetched_at",
    "status",
    "confidence",
    "source",
    "free_spots",
)


def _iso(value: datetime) -> str:
    """Serialize timestamps consistently, including an explicit UTC offset."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat()


def write_csv_gz(path: Path, rows: Iterable[dict[str, object]]) -> int:
    """Write rows to *path* and return the number of exported records."""
    count = 0
    with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
            count += 1
    return count


def _row(snapshot: OccupancySnapshot) -> dict[str, object]:
    return {
        "id": snapshot.id,
        "lot_id": snapshot.lot_id,
        "observed_at": _iso(snapshot.observed_at),
        "fetched_at": _iso(snapshot.fetched_at),
        "status": snapshot.status.value,
        "confidence": snapshot.confidence,
        "source": snapshot.source,
        "free_spots": snapshot.free_spots,
    }


async def export_occupancy(
    output: Path,
    *,
    since: datetime | None = None,
    until: datetime | None = None,
    sources: Sequence[str] | None = None,
) -> int:
    """Read snapshots and write an export plus provenance manifest."""
    statement = select(OccupancySnapshot).order_by(
        OccupancySnapshot.observed_at, OccupancySnapshot.id
    )
    if since is not None:
        statement = statement.where(OccupancySnapshot.observed_at >= since)
    if until is not None:
        statement = statement.where(OccupancySnapshot.observed_at < until)
    if sources:
        statement = statement.where(OccupancySnapshot.source.in_(sources))

    async with SessionLocal() as session:
        snapshots = list((await session.scalars(statement)).all())

    output.parent.mkdir(parents=True, exist_ok=True)
    count = write_csv_gz(output, (_row(snapshot) for snapshot in snapshots))
    manifest = {
        "format": "csv.gz",
        "fields": list(FIELDS),
        "row_count": count,
        "source_table": "occupancy_snapshots",
        "source_filter": list(sources or []),
        "since": _iso(since) if since else None,
        "until_exclusive": _iso(until) if until else None,
        "exported_at": _iso(datetime.now(UTC)),
        "mutates_database": False,
    }
    output.with_suffix(output.suffix + ".manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return count


def _parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Destination .csv.gz path")
    parser.add_argument("--since", type=_parse_time)
    parser.add_argument("--until", type=_parse_time)
    parser.add_argument("--source", action="append", dest="sources")
    args = parser.parse_args()
    count = asyncio.run(
        export_occupancy(
            args.output,
            since=args.since,
            until=args.until,
            sources=args.sources,
        )
    )
    print(f"exported {count} occupancy snapshot(s) to {args.output}")


if __name__ == "__main__":
    main()
