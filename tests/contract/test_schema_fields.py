"""DF-053: Contract regression — Pydantic response schemas must not drift silently.

Each test pins the field names of a public-facing Pydantic model. When a backend
developer adds, removes, or renames a field, this test fails and reminds them to
update the TypeScript types in ``frontend/src/types/index.ts``.

No database or network required.
"""

from __future__ import annotations

import pytest

from services.shared.schemas.appeal import (
    AppealOut,
    AppealsMeta,
    AppealSummary,
    CitationOut,
    DeadlineOut,
    DocumentOut,
    DraftOut,
    FieldOut,
    QuestionOut,
    ReviewOut,
    RuleOut,
)
from services.shared.schemas.booking import BookingOut, QuoteOut
from services.shared.schemas.listing import (
    AvailabilityWindowOut,
    ListingCreate,
    ListingOut,
    ListingSearchItem,
    ListingUpdate,
)
from services.shared.schemas.public_lot import LotOut, LotSearchResult
from services.shared.schemas.user import RoutineCreate, RoutineOut, UserOut


def _field_names(model: type) -> set[str]:
    return set(model.model_fields.keys())


_PINNED: list[tuple[type, set[str]]] = [
    (
        UserOut,
        {"id", "email", "roles"},
    ),
    (
        RoutineOut,
        {
            "id",
            "user_id",
            "label",
            "destination_lat",
            "destination_lon",
            "day_of_week",
            "departure_time",
            "city",
        },
    ),
    (
        RoutineCreate,
        {"destination_lat", "destination_lon", "day_of_week", "departure_time", "label"},
    ),
    (
        LotOut,
        {
            "id",
            "name",
            "lat",
            "lon",
            "city",
            "status",
            "source",
            "freshness_minutes",
            "observed_at",
            "fetched_at",
            "is_stale",
            "tariff_day",
            "tariff_night",
            "address",
            "capacity",
            "tariff_daily",
            "tariff_notes",
            "opening_hours",
            "tariff_day_text",
            "tariff_night_text",
            "tariff_daily_text",
            "confidence",
            "free_spots",
            "distance_m",
            "score",
        },
    ),
    (
        LotSearchResult,
        {"lots", "partial_error"},
    ),
    (
        QuoteOut,
        {"id", "listing_id", "start_at", "end_at", "total", "expires_at"},
    ),
    (
        BookingOut,
        {
            "id",
            "listing_id",
            "start_at",
            "end_at",
            "status",
            "payment_status",
            "nav_lat",
            "nav_lon",
            "total",
        },
    ),
    (
        ListingOut,
        {
            "id",
            "host_id",
            "lat",
            "lon",
            "city",
            "access_type",
            "state",
            "vehicle_limits",
            "parking_right_type",
            "rental_eligibility",
            "availability_windows",
        },
    ),
    (
        ListingCreate,
        {
            "lat",
            "lon",
            "city",
            "access_type",
            "parking_right_type",
            "rental_eligibility",
            "vehicle_limits",
            "availability_windows",
        },
    ),
    (
        ListingUpdate,
        {"access_type", "state", "vehicle_limits", "availability_windows"},
    ),
    (
        ListingSearchItem,
        {"id", "lat", "lon", "city", "access_type", "package_type", "distance_m", "total"},
    ),
    (
        AvailabilityWindowOut,
        {"id", "start_at", "end_at", "package_type", "price"},
    ),
    (
        AppealOut,
        {
            "id",
            "status",
            "fields",
            "ground",
            "facts",
            "evidence",
            "review",
            "draft",
            "document",
            "extraction_ok",
            "autofill_target",
            "autofill_sites",
            "submission_reference",
            "submitted_at",
            "created_at",
            "disclaimer",
        },
    ),
    (
        AppealSummary,
        {
            "id",
            "status",
            "ticket_number",
            "authority",
            "violation_date",
            "created_at",
            "submission_reference",
        },
    ),
    (
        AppealsMeta,
        {"grounds", "authorities", "disclaimer"},
    ),
    (
        FieldOut,
        {"value", "confidence", "uncertain", "problem", "source"},
    ),
    (
        RuleOut,
        {"id", "title", "text", "source"},
    ),
    (
        QuestionOut,
        {"key", "text", "blocking"},
    ),
    (
        DeadlineOut,
        {"deadline", "days_left", "status"},
    ),
    (
        ReviewOut,
        {"deadline", "route", "rules", "questions", "warnings", "can_draft"},
    ),
    (
        CitationOut,
        {"id", "title", "source", "quote"},
    ),
    (
        DraftOut,
        {
            "id",
            "version",
            "body",
            "text_hash",
            "citations",
            "edited_by_user",
            "approved",
            "unfilled_placeholders",
        },
    ),
    (
        DocumentOut,
        {"content_type", "size_bytes", "uploaded_at", "purge_after", "deleted"},
    ),
]


@pytest.mark.parametrize(
    "model,expected_fields",
    _PINNED,
    ids=[m.__name__ for m, _ in _PINNED],
)
def test_schema_fields_match_pinned(model: type, expected_fields: set[str]) -> None:
    actual = _field_names(model)
    added = actual - expected_fields
    removed = expected_fields - actual
    msg_parts: list[str] = []
    if added:
        msg_parts.append(f"New fields {added} — add them to frontend/src/types/index.ts")
    if removed:
        msg_parts.append(f"Removed fields {removed} — remove from frontend/src/types/index.ts")
    assert actual == expected_fields, f"{model.__name__}: {'; '.join(msg_parts)}"
