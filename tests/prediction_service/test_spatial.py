"""Tests for DF-063: Spatial feature calculations."""

from services.prediction_service.features.spatial import (
    LotLocation,
    alternative_parking_density,
    cluster_density,
    haversine_m,
    nearby_lots,
)

TEL_AVIV_CENTER = LotLocation("center", 32.0853, 34.7818)
TEL_AVIV_NORTH = LotLocation("north", 32.0900, 34.7818)
TEL_AVIV_SOUTH = LotLocation("south", 32.0800, 34.7818)
TEL_AVIV_FAR = LotLocation("far", 32.1200, 34.7818)


class TestHaversine:
    def test_same_point(self):
        assert haversine_m(32.0, 34.0, 32.0, 34.0) == 0.0

    def test_known_distance(self):
        d = haversine_m(32.0853, 34.7818, 32.0900, 34.7818)
        assert 500 < d < 600

    def test_symmetry(self):
        d1 = haversine_m(32.0, 34.0, 33.0, 35.0)
        d2 = haversine_m(33.0, 35.0, 32.0, 34.0)
        assert abs(d1 - d2) < 0.01


class TestNearbyLots:
    def test_finds_close_lots(self):
        all_lots = [TEL_AVIV_CENTER, TEL_AVIV_NORTH, TEL_AVIV_SOUTH, TEL_AVIV_FAR]
        near = nearby_lots(TEL_AVIV_CENTER, all_lots, 1000)
        ids = {lot.lot_id for lot, _ in near}
        assert "north" in ids
        assert "south" in ids
        assert "far" not in ids

    def test_excludes_self(self):
        all_lots = [TEL_AVIV_CENTER, TEL_AVIV_NORTH]
        near = nearby_lots(TEL_AVIV_CENTER, all_lots, 10000)
        assert all(lot.lot_id != "center" for lot, _ in near)

    def test_sorted_by_distance(self):
        all_lots = [TEL_AVIV_CENTER, TEL_AVIV_NORTH, TEL_AVIV_SOUTH, TEL_AVIV_FAR]
        near = nearby_lots(TEL_AVIV_CENTER, all_lots, 10000)
        distances = [d for _, d in near]
        assert distances == sorted(distances)


class TestClusterDensity:
    def test_density_at_radii(self):
        all_lots = [TEL_AVIV_CENTER, TEL_AVIV_NORTH, TEL_AVIV_SOUTH, TEL_AVIV_FAR]
        densities = cluster_density(TEL_AVIV_CENTER, all_lots)
        assert len(densities) == 4
        counts = [d.count for d in densities]
        assert counts == sorted(counts)

    def test_small_radius_fewer_lots(self):
        all_lots = [TEL_AVIV_CENTER, TEL_AVIV_NORTH, TEL_AVIV_FAR]
        densities = cluster_density(TEL_AVIV_CENTER, all_lots, radii=(100, 10000))
        assert densities[0].count <= densities[1].count


class TestAlternativeDensity:
    def test_no_alternatives(self):
        assert alternative_parking_density(TEL_AVIV_CENTER, [TEL_AVIV_CENTER]) == 0.0

    def test_all_nearby(self):
        all_lots = [TEL_AVIV_CENTER, TEL_AVIV_NORTH, TEL_AVIV_SOUTH]
        density = alternative_parking_density(TEL_AVIV_CENTER, all_lots, radius_m=10000)
        assert density == 1.0

    def test_some_far(self):
        all_lots = [TEL_AVIV_CENTER, TEL_AVIV_NORTH, TEL_AVIV_FAR]
        density = alternative_parking_density(TEL_AVIV_CENTER, all_lots, radius_m=1000)
        assert 0.0 < density < 1.0
