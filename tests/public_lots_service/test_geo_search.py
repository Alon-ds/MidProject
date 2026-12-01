"""Regression checks for database-side radius filtering of public parking lots."""

import httpx
import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.geo import bounding_box, haversine_m
from tests.public_lots_service.conftest import CENTER, add_lot

SEARCH = "/v1/lots/search"


async def test_radius_excludes_box_corners_and_preserves_distance(
    authed_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    center_lat, center_lon = CENTER
    within_lat, within_lon = center_lat + 0.005, center_lon
    corner_lat, corner_lon = center_lat + 0.008, center_lon + 0.008
    min_lat, max_lat, min_lon, max_lon = bounding_box(center_lat, center_lon, 1000)
    # Both corner coordinates pass the rectangular bounding box, but not the circle.
    assert min_lat <= corner_lat <= max_lat
    assert min_lon <= corner_lon <= max_lon
    assert haversine_m(center_lat, center_lon, corner_lat, corner_lon) > 1000

    await add_lot(db_session, "center", center_lat, center_lon)
    await add_lot(db_session, "inside-circle", within_lat, within_lon)
    await add_lot(db_session, "box-corner", corner_lat, corner_lon)
    await db_session.commit()

    response = await authed_client.get(
        SEARCH, params={"lat": center_lat, "lon": center_lon, "radius_m": 1000}
    )
    assert response.status_code == 200
    lots = {lot["id"]: lot for lot in response.json()["lots"]}
    assert set(lots) == {"center", "inside-circle"}
    assert lots["center"]["distance_m"] == 0.0
    expected = haversine_m(center_lat, center_lon, within_lat, within_lon)
    assert lots["inside-circle"]["distance_m"] == pytest.approx(expected, abs=0.1)
    assert 0 <= lots["inside-circle"]["distance_m"] <= 1000


async def test_radius_filter_is_part_of_the_sql_query(
    authed_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    await add_lot(db_session, "sql-circle", *CENTER)
    await db_session.commit()
    statements: list[str] = []

    def inspect_query(conn, cursor, statement, parameters, context, executemany) -> None:
        if "FROM public_lots" in statement:
            statements.append(statement.lower())

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", inspect_query)
    try:
        response = await authed_client.get(
            SEARCH, params={"lat": CENTER[0], "lon": CENTER[1], "radius_m": 500}
        )
    finally:
        event.remove(engine, "before_cursor_execute", inspect_query)

    assert response.status_code == 200
    assert [lot["id"] for lot in response.json()["lots"]] == ["sql-circle"]
    assert len(statements) == 1
    sql = statements[0]
    assert "asin(" in sql and "sqrt(" in sql
    assert "between" in sql and "where" in sql


async def test_radius_search_without_matches_returns_empty_list(
    authed_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    await add_lot(db_session, "out-of-range", CENTER[0] + 0.05, CENTER[1] + 0.05)
    await db_session.commit()
    response = await authed_client.get(
        SEARCH, params={"lat": CENTER[0], "lon": CENTER[1], "radius_m": 100}
    )
    assert response.status_code == 200
    assert response.json()["lots"] == []
