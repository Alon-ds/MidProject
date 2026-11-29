import enum


def enum_values(e: type[enum.Enum]) -> list[str]:
    """``values_callable`` for SQLAlchemy ``Enum``: persist member values, not names."""
    return [m.value for m in e]
