"""Export historical occupancy observations without mutating the database.

The query runs in one REPEATABLE READ, READ ONLY transaction. The output is a
gzip-compressed CSV whose bytes depend only on the exported rows, plus a JSON
manifest recording the query, observation period, row counts and file hash.
Do not commit exported raw data.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import gzip
import hashlib
import io
import json
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select, text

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
    "source_type",
)

# Only snapshots written by the municipality GIS poll count as real observations.
GIS_SOURCE = "live"
SOURCE_TYPES = {GIS_SOURCE: "real_gis", "sample": "synthetic", "cv": "camera"}


def _iso(value: datetime) -> str:
    """Serialize timestamps consistently, including an explicit UTC offset."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat()


def write_csv_gz(path: Path, rows: Iterable[dict[str, object]]) -> int:
    """Write rows to *path* and return the number of exported records."""
    count = 0
    with (
        path.open("wb") as raw,
        # A fixed mtime and no stored name keep identical rows byte-identical.
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as packed,
        io.TextIOWrapper(packed, encoding="utf-8", newline="") as stream,
    ):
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
        "source_type": SOURCE_TYPES.get(snapshot.source, "unknown"),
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
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        snapshots = list((await session.scalars(statement)).all())

    output.parent.mkdir(parents=True, exist_ok=True)
    count = write_csv_gz(output, (_row(snapshot) for snapshot in snapshots))
    manifest = {
        "format": "csv.gz",
        "fields": list(FIELDS),
        "row_count": count,
        "source_table": "occupancy_snapshots",
        "source_filter": list(sources or []),
        "rows_by_source": dict(sorted(Counter(s.source for s in snapshots).items())),
        "lots": len({s.lot_id for s in snapshots}),
        "observed_min": _iso(min(s.observed_at for s in snapshots)) if snapshots else None,
        "observed_max": _iso(max(s.observed_at for s in snapshots)) if snapshots else None,
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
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
    parser.add_argument(
        "--source",
        action="append",
        dest="sources",
        help=f"repeatable; defaults to {GIS_SOURCE!r} (GIS observations, no camera data)",
    )
    args = parser.parse_args()
    count = asyncio.run(
        export_occupancy(
            args.output,
            since=args.since,
            until=args.until,
            sources=args.sources or [GIS_SOURCE],
        )
    )
    print(f"exported {count} occupancy snapshot(s) to {args.output}")


if __name__ == "__main__":
    main()
