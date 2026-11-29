from datetime import UTC, datetime


def utcnow() -> datetime:
    """Single time source for the appeals service; tests monkeypatch this to move the clock."""
    return datetime.now(UTC)
