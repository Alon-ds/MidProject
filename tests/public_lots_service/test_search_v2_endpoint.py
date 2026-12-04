"""Hard constraints of Search V2 through the real endpoint. The route provider is mocked."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from services.public_lots_service.routes import lots
from services.public_lots_service.services.pricing import Tariff
from services.public_lots_service.services.routing_policy import routing_policy
from services.shared.config import settings
from tests.public_lots_service.conftest import CENTER, add_lot

ARRIVAL = datetime(2030, 1, 1, 8, 0, tzinfo=UTC)
Search = Callable[..., Awaitable[httpx.Response]]


@pytest.fixture
def search(authed_client: httpx.AsyncClient) -> Search:
    async def post(**body: object) -> httpx.Response:
        payload = {"destination": {"lat": CENTER[0], "lon": CENTER[1]}, **body}
        return await authed_client.post("/v1/lots/search/v2", json=payload)

    return post


@pytest.fixture
def verified_tariffs(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stands in for a verified tariff registry, which does not exist yet."""
    monkeypatch.setattr(
        lots,
        "Tariff",
        lambda **kw: Tariff(
            **{
                **kw,
                "verified": True,
                "source": "verified test registry",
                "currency": "ILS",
                "billing_unit": "hour",
                "billing_increment_minutes": 60,
            }
        ),
    )


async def lot(session: AsyncSession, tariff_day: float | None) -> None:
    await add_lot(session, "a", CENTER[0], CENTER[1], tariff_day=tariff_day)
    await session.commit()


def stay(minutes: int = 120) -> dict[str, object]:
    return {"arrival_at": ARRIVAL.isoformat(), "duration_minutes": minutes}


@pytest.mark.parametrize(("tariff_day", "budget"), [(0.0, 0), (None, 10_000), (20.0, 1_000_000)])
async def test_unverified_or_unknown_tariffs_never_satisfy_a_budget(
    search: Search, db_session: AsyncSession, tariff_day: float | None, budget: int
) -> None:
    await lot(db_session, tariff_day)
    body = (await search(**stay(), max_total_agorot=budget)).json()
    assert body["recommendations"] == []
    assert body["constraint_messages"]


async def test_without_a_budget_an_unknown_price_stays_unknown(
    search: Search, db_session: AsyncSession
) -> None:
    await lot(db_session, None)
    (found,) = (await search(**stay())).json()["recommendations"]
    assert (found["price"]["status"], found["price"]["total_agorot"]) == ("unavailable", None)
    assert found["availability"]["tier"] == "UNKNOWN"


async def test_verified_free_parking_satisfies_a_zero_budget(
    search: Search, db_session: AsyncSession, verified_tariffs: None
) -> None:
    await lot(db_session, 0.0)
    (found,) = (await search(**stay(), max_total_agorot=0)).json()["recommendations"]
    assert (found["price"]["status"], found["price"]["total_agorot"]) == ("exact", 0)


@pytest.mark.parametrize(("budget", "count"), [(3999, 0), (4000, 1)])
async def test_exact_price_is_compared_with_the_budget_to_the_agora(
    search: Search, db_session: AsyncSession, verified_tariffs: None, budget: int, count: int
) -> None:
    await lot(db_session, 20.0)
    body = (await search(**stay(), max_total_agorot=budget)).json()
    assert len(body["recommendations"]) == count


async def test_negative_tariff_and_negative_budget_are_not_accepted(
    search: Search, db_session: AsyncSession, verified_tariffs: None
) -> None:
    await lot(db_session, -5.0)
    assert (await search(**stay(), max_total_agorot=10_000)).json()["recommendations"] == []
    assert (await search(**stay(), max_total_agorot=-1)).status_code == 422


async def test_missing_route_and_arrival_means_no_price_and_no_invented_arrival(
    search: Search, db_session: AsyncSession, verified_tariffs: None
) -> None:
    await lot(db_session, 20.0)
    request = {"departure_at": ARRIVAL.isoformat(), "duration_minutes": 60}
    (found,) = (await search(**request)).json()["recommendations"]
    assert found["parking_arrival_at"] is None
    assert found["price"]["status"] == "unavailable"
    assert (await search(**request, max_total_agorot=10_000)).json()["recommendations"] == []


@pytest.mark.parametrize(
    "interval",
    [
        {"arrival_at": ARRIVAL.isoformat(), "exit_at": ARRIVAL.isoformat()},
        {"exit_at": "2020-01-01T00:00:00Z"},
        {
            "departure_at": ARRIVAL.isoformat(),
            "exit_at": (ARRIVAL + timedelta(hours=2)).isoformat(),
            "duration_minutes": 60,
        },
    ],
    ids=["exit-not-after-arrival", "exit-already-past", "two-unreconciled-constraints"],
)
async def test_invalid_parking_interval_is_422(search: Search, interval: dict[str, object]) -> None:
    resp = await search(**interval)
    assert resp.status_code == 422, resp.text


class SlowTraffic:
    def calculate_routes(self, **_: object) -> dict:
        return {"Routes": [{"Summary": {"Duration": 600}}]}


async def test_lot_reached_after_the_fixed_exit_is_removed(
    search: Search, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "SEARCH_V2_ROUTING_ENABLED", True)
    monkeypatch.setattr(routing_policy, "_client_factory", SlowTraffic)
    await lot(db_session, 20.0)
    body = (
        await search(
            origin={"lat": 31.9, "lon": 34.8},
            departure_at=ARRIVAL.isoformat(),
            exit_at=(ARRIVAL + timedelta(minutes=5)).isoformat(),
        )
    ).json()
    assert body["recommendations"] == []
    assert any("exit" in message for message in body["constraint_messages"])


async def test_exhausted_route_budget_degrades_the_search(
    search: Search, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "SEARCH_V2_ROUTING_ENABLED", True)
    monkeypatch.setattr(settings, "SEARCH_V2_ROUTE_CALLS_PER_DAY", 0)
    monkeypatch.setattr(routing_policy, "_client_factory", SlowTraffic)
    await lot(db_session, 20.0)
    body = (await search(origin={"lat": 31.9, "lon": 34.8})).json()
    (found,) = body["recommendations"]
    assert found["driving"]["status"] == "unavailable"
    assert any("budget" in message for message in body["degradation_messages"])
