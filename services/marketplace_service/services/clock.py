from datetime import UTC, datetime


def utcnow() -> datetime:
    """Single time source for the marketplace; tests monkeypatch this to move the clock."""
    return datetime.now(UTC)
