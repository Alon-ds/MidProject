from services.prediction_service.sources import GIS_LAYERS, SOURCES


def test_sources_are_unique_and_disabled() -> None:
    assert len({source.key for source in SOURCES}) == len(SOURCES)
    assert all(not source.enabled for source in SOURCES)
    assert all(source.interval_seconds > 0 for source in SOURCES)


def test_expected_gis_layers_are_registered() -> None:
    assert {layer for layer, _, _ in GIS_LAYERS} == {
        970,
        556,
        555,
        488,
        476,
        410,
        745,
        579,
        479,
        636,
        925,
    }


def test_camera_locations_and_roadworks_are_not_live_availability() -> None:
    categories = {source.key: source.category for source in SOURCES}
    assert categories["tlv_476"] == "camera_locations"
    assert categories["tlv_479"] == "roadworks"
