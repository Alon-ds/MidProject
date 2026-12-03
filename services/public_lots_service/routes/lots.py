import asyncio
import hmac
import math as _math
from datetime import UTC, datetime
from datetime import timedelta as _td

import boto3
from botocore.config import Config as _BotoConfig
from fastapi import APIRouter, Depends, Header, Query
from pydantic import AwareDatetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.public_lots_service.services import ranking, ranking_v2
from services.public_lots_service.services.geo_query import distance_m
from services.public_lots_service.services.gis_client import fetch_layer_970
from services.public_lots_service.services.ingestion import ingest_lots
from services.public_lots_service.services.navigation_provider import (
    driving_eta,
    walking_eta,
)
from services.public_lots_service.services.occupancy_provider import (
    OccupancyReading,
    get_occupancies,
    get_occupancy,
)
from services.public_lots_service.services.pricing import Tariff, calculate_price
from services.public_lots_service.services.ranking_v2 import CandidateV2 as _CandidateV2
from services.shared.auth import UNAUTHENTICATED, get_current_user
from services.shared.config import settings
from services.shared.database import get_session
from services.shared.errors import NOT_FOUND, AppError
from services.shared.geo import bounding_box
from services.shared.models import LotStatus, PublicLot, User
from services.shared.models.user import DEFAULT_CITY
from services.shared.schemas.public_lot import LotOut, LotSearchResult
from services.shared.schemas.search import RankedOption
from services.shared.schemas.search_v2 import (
    AvailabilityEvidenceSchema,
    AvailabilitySource,
    AvailabilityTier,
    JourneyLegSchema,
    ParkingKind,
    PriceEstimateSchema,
    PriceStatus,
    RankingExplanationSchema,
    RecommendedLotSchema,
    RouteStatus,
    SearchRequestV2,
    SearchResponseV2,
)

router = APIRouter(prefix="/v1/lots", tags=["lots"])

# Forecast-only lots have no snapshot age; sort them after any live reading on ties.
NO_FRESHNESS = 1e6


def _lot_out(lot: PublicLot, reading: OccupancyReading) -> LotOut:
    return LotOut(
        id=lot.id,
        name=lot.name,
        lat=lot.lat,
        lon=lot.lon,
        city=lot.city,
        status=reading.status,
        source=reading.source,
        freshness_minutes=reading.freshness_minutes,
        observed_at=reading.observed_at,
        fetched_at=reading.fetched_at,
        is_stale=reading.is_stale,
        tariff_day=lot.tariff_day,
        tariff_night=lot.tariff_night,
        address=lot.address,
        capacity=lot.capacity,
        tariff_daily=lot.tariff_daily,
        tariff_notes=lot.tariff_notes,
        opening_hours=lot.opening_hours,
        tariff_day_text=lot.tariff_day_text,
        tariff_night_text=lot.tariff_night_text,
        tariff_daily_text=lot.tariff_daily_text,
        confidence=reading.confidence,
        free_spots=reading.free_spots if lot.cv_enabled else None,
    )


def require_internal_key(x_internal_key: str | None = Header(default=None)) -> None:
    """Service-to-service calls (GIS Lambda, cv-edge-service) carry the shared internal key."""
    expected = settings.INTERNAL_API_KEY
    if (
        not expected
        or not x_internal_key
        or not hmac.compare_digest(x_internal_key.encode(), expected.encode())
    ):
        raise AppError(UNAUTHENTICATED, "Invalid internal key", 401)


@router.post("/ingest", dependencies=[Depends(require_internal_key)])
async def ingest(session: AsyncSession = Depends(get_session)) -> dict[str, int]:
    raws = await fetch_layer_970()
    if not raws:
        # Fail loudly (the Lambda then fails and retries) instead of reporting a silent success.
        raise AppError("GIS_UNAVAILABLE", "GIS returned no parking lots", 502)
    return await ingest_lots(session, raws)


@router.get("/search", response_model=LotSearchResult)
async def search(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    radius_m: int = Query(default=1000, ge=1, le=5000),
    city: str = DEFAULT_CITY,
    at: AwareDatetime | None = Query(
        default=None, description="Arrival time; > 30 min ahead switches to the forecast"
    ),
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> LotSearchResult:
    now = datetime.now(UTC)
    arrival = at or now
    min_lat, max_lat, min_lon, max_lon = bounding_box(lat, lon, radius_m)
    distance_expr = distance_m(lat, lon)
    rows = (
        await session.execute(
            select(PublicLot, distance_expr.label("distance_m")).where(
                PublicLot.city == city,
                PublicLot.lat.between(min_lat, max_lat),
                PublicLot.lon.between(min_lon, max_lon),
                distance_expr <= radius_m,
            )
        )
    ).all()
    # Filter the exact circle in PostgreSQL rather than hydrating all box matches.
    candidates = [(lot, float(distance)) for lot, distance in rows]

    max_tariff = max(
        (lot.tariff_day for lot, _ in candidates if lot.tariff_day is not None), default=0.0
    )
    readings = await get_occupancies(session, [lot.id for lot, _ in candidates], arrival, now=now)
    outs: dict[str, LotOut] = {}
    options: list[RankedOption] = []
    for lot, distance in candidates:
        reading = readings[lot.id]
        option = RankedOption(
            availability=ranking.availability(reading.status, reading.confidence, reading.is_stale),
            price_norm=ranking.price_norm(lot.tariff_day, max_tariff),
            distance_norm=distance / radius_m,
            preference_fit=ranking.DEFAULT_PREFERENCE_FIT,
            freshness_minutes=(
                reading.freshness_minutes if reading.freshness_minutes is not None else NO_FRESHNESS
            ),
            distance_m=distance,
            lot_id=lot.id,
        )
        options.append(option)
        out = _lot_out(lot, reading)
        out.distance_m = round(distance, 1)
        out.score = ranking.score(option)
        outs[lot.id] = out
    return LotSearchResult(lots=[outs[o.lot_id] for o in ranking.rank(options)])


@router.get("/{lot_id}", response_model=LotOut)
async def get_lot(
    lot_id: str,
    at: AwareDatetime | None = Query(default=None),
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> LotOut:
    lot = await session.get(PublicLot, lot_id)
    if lot is None:
        raise AppError(NOT_FOUND, "Lot not found", 404)
    now = datetime.now(UTC)
    return _lot_out(lot, await get_occupancy(session, lot.id, at or now, now=now))


# ---------------------------------------------------------------------------
# Search V2 — unified smart recommendation endpoint
# ---------------------------------------------------------------------------

SHORTLIST_CAP = 10  # max candidates forwarded to routing/pricing


def _lot_status_to_tier(status: LotStatus) -> AvailabilityTier:
    return AvailabilityTier(status.value)


def _availability_source(source: str) -> AvailabilitySource:
    return (
        AvailabilitySource(source)
        if source in AvailabilitySource._value2member_map_
        else AvailabilitySource.none
    )


@router.post("/search/v2", response_model=SearchResponseV2)
async def search_v2(
    body: SearchRequestV2,
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> SearchResponseV2:
    now = datetime.now(UTC)
    departure = body.departure_at or now
    arrival_time = body.arrival_at or departure

    constraint_messages: list[str] = []
    degradation_messages: list[str] = []

    # INT-008: V2 covers public lots only; private marketplace is a separate service.
    if body.parking_kind == ParkingKind.private:
        degradation_messages.append(
            "V2 search covers public lots only; use the marketplace for private parking"
        )
        return SearchResponseV2(
            recommendations=[],
            total_candidates=0,
            shortlisted=0,
            routing_active=False,
            generated_at=now,
            constraint_messages=[],
            degradation_messages=degradation_messages,
        )

    # 1. Spatial candidates from PostgreSQL.
    min_lat, max_lat, min_lon, max_lon = bounding_box(
        body.destination.lat, body.destination.lon, body.radius_m
    )
    dist_expr = distance_m(body.destination.lat, body.destination.lon)
    rows = (
        await session.execute(
            select(PublicLot, dist_expr.label("distance_m")).where(
                PublicLot.city == body.city,
                PublicLot.lat.between(min_lat, max_lat),
                PublicLot.lon.between(min_lon, max_lon),
                dist_expr <= body.radius_m,
            )
        )
    ).all()
    total_candidates = len(rows)
    db_candidates = [(lot, float(d)) for lot, d in rows]

    # 2. Batch occupancy.
    readings = await get_occupancies(
        session, [lot.id for lot, _ in db_candidates], arrival_time, now=now
    )

    # 3. Build candidates.
    candidates: list[_CandidateV2] = []
    for lot, dist in db_candidates:
        reading = readings[lot.id]
        candidates.append(
            _CandidateV2(
                lot_id=lot.id,
                # Forecast/sample evidence is not validated for production ranking.
                status=reading.status if reading.source == "live" else LotStatus.UNKNOWN,
                confidence=reading.confidence if reading.source == "live" else 0.0,
                is_stale=reading.is_stale,
                source=reading.source if reading.source == "live" else "none",
                freshness_minutes=reading.freshness_minutes if reading.source == "live" else None,
                distance_m=dist,
            )
        )

    # 4. Hard constraints: remove closed lots before routing (saves AWS calls).
    constrained = ranking_v2.apply_hard_constraints(candidates, exclude_closed=True)
    for _, reason in constrained.removed:
        constraint_messages.append(reason)

    # 5. Shortlist by straight-line distance before AWS routing.
    shortlist = sorted(constrained.passed, key=lambda c: c.distance_m)[:SHORTLIST_CAP]
    lot_lookup: dict[str, PublicLot] = {lot.id: lot for lot, _ in db_candidates}

    # 6. Routing — per-lot driving and walking ETAs from Amazon Location Routes V2.
    #    Routing happens BEFORE pricing so each lot's parking_arrival_at informs
    #    the candidate-specific price window (INT-013).
    #    Bounded concurrency: at most 4 simultaneous AWS calls (INT-015).
    routing_active = False
    routed: list[_CandidateV2] = list(shortlist)

    if body.routing_enabled and body.origin and settings.SEARCH_V2_ROUTING_ENABLED:
        routing_active = True
        origin = body.origin  # narrowed: CoordV2 | None -> CoordV2

        aws_client = None
        try:
            aws_client = boto3.client(
                "geo-routes",
                region_name=settings.AWS_REGION,
                config=_BotoConfig(connect_timeout=3, read_timeout=5, retries={"max_attempts": 1}),
            )
        except Exception:
            # INT-016: provider init failure — degrade gracefully, don't crash.
            degradation_messages.append("routing provider unavailable")

        if aws_client is not None:
            _sem = asyncio.Semaphore(settings.SEARCH_V2_ROUTE_CONCURRENCY)

            async def _route_lot(c: _CandidateV2) -> _CandidateV2:
                lot = lot_lookup[c.lot_id]
                drive_s: int | None = None
                walk_s: int | None = None
                async with _sem:
                    try:
                        drive_s, _ = await asyncio.wait_for(
                            driving_eta(
                                aws_client,
                                (origin.lat, origin.lon),
                                (lot.lat, lot.lon),
                                departure,
                            ),
                            timeout=settings.SEARCH_V2_ROUTE_TIMEOUT_SECONDS,
                        )
                    except Exception:
                        degradation_messages.append(f"driving ETA unavailable for lot {c.lot_id}")
                    try:
                        walk_res = await asyncio.wait_for(
                            walking_eta(
                                aws_client,
                                (lot.lat, lot.lon),
                                (body.destination.lat, body.destination.lon),
                            ),
                            timeout=settings.SEARCH_V2_ROUTE_TIMEOUT_SECONDS,
                        )
                        walk_s = walk_res.duration_seconds
                    except Exception:
                        degradation_messages.append(f"walking ETA unavailable for lot {c.lot_id}")
                return _CandidateV2(
                    lot_id=c.lot_id,
                    status=c.status,
                    confidence=c.confidence,
                    is_stale=c.is_stale,
                    source=c.source,
                    freshness_minutes=c.freshness_minutes,
                    distance_m=c.distance_m,
                    drive_seconds=drive_s,
                    walk_seconds=walk_s,
                )

            routed = list(await asyncio.gather(*[_route_lot(c) for c in shortlist]))

    elif body.routing_enabled and body.origin:
        degradation_messages.append("routing disabled by server policy")

    # 7. Pricing — uses candidate-specific parking_arrival_at when routing succeeded (INT-013).
    #    GIS tariffs are unverified; pricing always returns "unavailable" until a verified
    #    tariff registry is integrated.
    priced: list[_CandidateV2] = []
    for c in routed:
        lot = lot_lookup[c.lot_id]

        # Explicit manual arrival wins. Without it, a route is required to know
        # when the vehicle reaches the lot; never use departure as a fake arrival.
        lot_arrival: datetime | None = body.arrival_at
        if lot_arrival is None and c.drive_seconds is not None:
            lot_arrival = departure + _td(seconds=c.drive_seconds)

        lot_exit = body.exit_at
        dur_minutes: int | None = body.duration_minutes
        if dur_minutes is None and lot_exit is not None and lot_arrival is not None:
            dur_minutes = _math.ceil((lot_exit - lot_arrival).total_seconds() / 60)
            if dur_minutes <= 0:
                dur_minutes = None

        hourly_agorot: int | None = None
        if lot.tariff_day is not None:
            try:
                val = float(lot.tariff_day)
                if 0 <= val and val == val and val != float("inf"):
                    hourly_agorot = round(val * 100)
            except (TypeError, ValueError):
                pass

        if lot_arrival is not None and dur_minutes and hourly_agorot is not None:
            # Tariff is unverified (GIS source) — calculate_price returns unavailable.
            calc = calculate_price(
                duration_minutes=dur_minutes,
                tariff=Tariff(hourly_agorot=hourly_agorot, verified=False),
            )
        else:

            class _Stub:
                status = "unavailable"
                total_agorot = None
                billed_hours = 0
                capped_by_daily_maximum = False
                reason = "pricing not applicable"

            calc = _Stub()  # type: ignore[assignment]

        priced.append(
            _CandidateV2(
                lot_id=c.lot_id,
                status=c.status,
                confidence=c.confidence,
                is_stale=c.is_stale,
                source=c.source,
                freshness_minutes=c.freshness_minutes,
                distance_m=c.distance_m,
                total_cost_agorot=calc.total_agorot,
                cost_status=calc.status,
                drive_seconds=c.drive_seconds,
                walk_seconds=c.walk_seconds,
            )
        )

    # 8. Re-apply budget constraint now that we have per-candidate prices.
    if body.max_total_agorot is not None:
        budget_result = ranking_v2.apply_hard_constraints(
            priced, max_total_agorot=body.max_total_agorot
        )
        for _, reason in budget_result.removed:
            constraint_messages.append(reason)
        priced = budget_result.passed

    # 9. Rank and take top 3.
    ranked = ranking_v2.rank(priced, radius_m=body.radius_m)
    top3 = ranked[:3]

    recommendations: list[RecommendedLotSchema] = []
    for sc in top3:
        c = sc.candidate
        lot = lot_lookup[c.lot_id]

        drive_arrival: datetime | None = body.arrival_at
        dest_arrival: datetime | None = None
        if drive_arrival is None and c.drive_seconds is not None:
            drive_arrival = departure + _td(seconds=c.drive_seconds)
        if drive_arrival is not None and c.walk_seconds is not None:
            dest_arrival = drive_arrival + _td(seconds=c.walk_seconds)

        recommendations.append(
            RecommendedLotSchema(
                lot_id=lot.id,
                name=lot.name,
                lat=lot.lat,
                lon=lot.lon,
                address=lot.address,
                parking_arrival_at=drive_arrival,
                destination_arrival_at=dest_arrival,
                driving=JourneyLegSchema(
                    duration_seconds=c.drive_seconds,
                    status=RouteStatus.exact
                    if c.drive_seconds is not None
                    else RouteStatus.unavailable,
                    provider="amazon_location_routes_v2" if c.drive_seconds is not None else None,
                ),
                walking=JourneyLegSchema(
                    duration_seconds=c.walk_seconds,
                    status=RouteStatus.exact
                    if c.walk_seconds is not None
                    else RouteStatus.unavailable,
                    provider="amazon_location_routes_v2" if c.walk_seconds is not None else None,
                ),
                price=PriceEstimateSchema(
                    total_agorot=c.total_cost_agorot,
                    status=PriceStatus(c.cost_status),
                    billed_hours=None,
                    unavailable_reason="tariff not verified"
                    if c.total_cost_agorot is None
                    else None,
                ),
                availability=AvailabilityEvidenceSchema(
                    tier=_lot_status_to_tier(c.status),
                    source=_availability_source(c.source),
                    is_stale=c.is_stale,
                    freshness_minutes=c.freshness_minutes,
                    confidence=c.confidence,
                ),
                distance_m=c.distance_m,
                ranking=RankingExplanationSchema(
                    score=sc.score,
                    availability_score=sc.availability_score,
                    price_score=sc.price_score,
                    drive_score=sc.drive_score,
                    walk_score=sc.walk_score,
                    distance_score=sc.distance_score,
                    reasons=sc.reasons,
                    missing=sc.missing,
                    limitations=sc.limitations,
                ),
            )
        )

    return SearchResponseV2(
        recommendations=recommendations,
        total_candidates=total_candidates,
        shortlisted=len(shortlist),
        routing_active=routing_active,
        generated_at=now,
        constraint_messages=list(dict.fromkeys(constraint_messages)),
        degradation_messages=list(dict.fromkeys(degradation_messages)),
    )
