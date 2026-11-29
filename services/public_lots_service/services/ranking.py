from services.shared.models import LotStatus
from services.shared.schemas.search import RankedOption

# S = 0.35*A + 0.25*(1-P) + 0.25*(1-D) + 0.15*F
W_AVAILABILITY = 0.35
W_PRICE = 0.25
W_DISTANCE = 0.25
W_PREFERENCE = 0.15

# Base availability per status; multiplied by the reading's confidence.
STATUS_AVAILABILITY: dict[LotStatus, float] = {
    LotStatus.AVAILABLE: 0.9,
    LotStatus.LIMITED: 0.5,
    LotStatus.FULL: 0.05,
    LotStatus.CLOSED: 0.0,
    LotStatus.UNKNOWN: 0.3,
}

# No user preferences are modelled yet: neutral preference fit.
DEFAULT_PREFERENCE_FIT = 0.5


def availability(status: LotStatus, confidence: float) -> float:
    return STATUS_AVAILABILITY[status] * confidence


def score(option: RankedOption) -> float:
    return (
        W_AVAILABILITY * option.availability
        + W_PRICE * (1 - option.price_norm)
        + W_DISTANCE * (1 - option.distance_norm)
        + W_PREFERENCE * option.preference_fit
    )


def rank(options: list[RankedOption]) -> list[RankedOption]:
    """Best first: score desc, then freshness asc, distance asc, lot_id asc."""
    return sorted(
        options,
        key=lambda o: (-score(o), o.freshness_minutes, o.distance_m, o.lot_id),
    )
