"""DF-061: Parking demand feature registry.

Each feature has documented provenance, type, availability, and research status.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import timedelta


class DataType(str, enum.Enum):
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
    CATEGORICAL = "categorical"
    DATETIME = "datetime"


class ResearchStatus(str, enum.Enum):
    AVAILABLE = "available"
    PLANNED = "planned"
    EXPERIMENTAL = "experimental"
    NOT_FEASIBLE = "not_feasible"


class MissingPolicy(str, enum.Enum):
    DROP = "drop"
    FILL_ZERO = "fill_zero"
    FILL_MEAN = "fill_mean"
    FILL_MEDIAN = "fill_median"
    FILL_MODE = "fill_mode"
    FORWARD_FILL = "forward_fill"
    ABSTAIN = "abstain"


@dataclass(frozen=True)
class FeatureDefinition:
    name: str
    description: str
    source: str
    data_type: DataType
    unit: str
    update_cadence: timedelta | None
    missing_value_policy: MissingPolicy
    leakage_risk: str
    expected_operational_cost: str
    research_status: ResearchStatus
    availability_timestamp: str = ""
    tags: tuple[str, ...] = ()


FEATURE_REGISTRY: dict[str, FeatureDefinition] = {}


def register(f: FeatureDefinition) -> FeatureDefinition:
    FEATURE_REGISTRY[f.name] = f
    return f


def get_feature(name: str) -> FeatureDefinition | None:
    return FEATURE_REGISTRY.get(name)


def list_features(
    status: ResearchStatus | None = None,
    tag: str | None = None,
) -> list[FeatureDefinition]:
    out = list(FEATURE_REGISTRY.values())
    if status is not None:
        out = [f for f in out if f.research_status == status]
    if tag is not None:
        out = [f for f in out if tag in f.tags]
    return out


# ---------------------------------------------------------------------------
# Initial feature definitions
# ---------------------------------------------------------------------------
register(
    FeatureDefinition(
        name="hour_of_day",
        description="Hour component of the target timestamp (0-23)",
        source="target_timestamp",
        data_type=DataType.INT,
        unit="hour",
        update_cadence=None,
        missing_value_policy=MissingPolicy.DROP,
        leakage_risk="none",
        expected_operational_cost="negligible",
        research_status=ResearchStatus.AVAILABLE,
        tags=("temporal", "baseline"),
    )
)

register(
    FeatureDefinition(
        name="day_of_week",
        description="ISO weekday (1=Monday .. 7=Sunday)",
        source="target_timestamp",
        data_type=DataType.INT,
        unit="iso_weekday",
        update_cadence=None,
        missing_value_policy=MissingPolicy.DROP,
        leakage_risk="none",
        expected_operational_cost="negligible",
        research_status=ResearchStatus.AVAILABLE,
        tags=("temporal", "baseline"),
    )
)

register(
    FeatureDefinition(
        name="is_friday_or_saturday",
        description="Whether the target falls on Friday or Saturday (Israel weekend)",
        source="target_timestamp",
        data_type=DataType.BOOL,
        unit="boolean",
        update_cadence=None,
        missing_value_policy=MissingPolicy.FILL_ZERO,
        leakage_risk="none",
        expected_operational_cost="negligible",
        research_status=ResearchStatus.AVAILABLE,
        tags=("temporal", "baseline"),
    )
)

register(
    FeatureDefinition(
        name="is_holiday",
        description="Whether the target date is an Israeli public holiday",
        source="hebrew_calendar_api_or_static_list",
        data_type=DataType.BOOL,
        unit="boolean",
        update_cadence=timedelta(days=365),
        missing_value_policy=MissingPolicy.FILL_ZERO,
        leakage_risk="none — holidays are known in advance",
        expected_operational_cost="negligible (static list)",
        research_status=ResearchStatus.PLANNED,
        tags=("temporal", "calendar"),
    )
)

register(
    FeatureDefinition(
        name="is_holiday_eve",
        description="Whether the target date is the eve of an Israeli public holiday",
        source="hebrew_calendar_api_or_static_list",
        data_type=DataType.BOOL,
        unit="boolean",
        update_cadence=timedelta(days=365),
        missing_value_policy=MissingPolicy.FILL_ZERO,
        leakage_risk="none — holiday eves are known in advance",
        expected_operational_cost="negligible (static list)",
        research_status=ResearchStatus.PLANNED,
        tags=("temporal", "calendar"),
    )
)

register(
    FeatureDefinition(
        name="is_raining",
        description="Whether rain is occurring or forecast at the target time",
        source="weather_api",
        data_type=DataType.BOOL,
        unit="boolean",
        update_cadence=timedelta(hours=1),
        missing_value_policy=MissingPolicy.FILL_ZERO,
        leakage_risk="must use forecast, not actual weather at target time",
        expected_operational_cost="weather API call (rate-limited)",
        research_status=ResearchStatus.PLANNED,
        tags=("weather",),
    )
)

register(
    FeatureDefinition(
        name="temperature_c",
        description="Air temperature in Celsius at the target time",
        source="weather_api",
        data_type=DataType.FLOAT,
        unit="celsius",
        update_cadence=timedelta(hours=1),
        missing_value_policy=MissingPolicy.FILL_MEAN,
        leakage_risk="must use forecast, not actual temperature at target time",
        expected_operational_cost="weather API call (rate-limited)",
        research_status=ResearchStatus.PLANNED,
        tags=("weather",),
    )
)

register(
    FeatureDefinition(
        name="current_occupancy_pct",
        description="Most recent occupancy percentage from live GIS or gate camera",
        source="gis_layer_970 / cv_edge_service",
        data_type=DataType.FLOAT,
        unit="percent (0-100)",
        update_cadence=timedelta(minutes=2),
        missing_value_policy=MissingPolicy.ABSTAIN,
        leakage_risk="high — must only use readings strictly before the target time",
        expected_operational_cost="negligible (already ingested)",
        research_status=ResearchStatus.AVAILABLE,
        tags=("occupancy", "baseline"),
    )
)

register(
    FeatureDefinition(
        name="historical_occupancy_mean",
        description="Mean occupancy for the same lot/hour/weekday over the past 90 days",
        source="occupancy_snapshots table",
        data_type=DataType.FLOAT,
        unit="percent (0-100)",
        update_cadence=timedelta(hours=1),
        missing_value_policy=MissingPolicy.FILL_MEAN,
        leakage_risk="must use only data before the training cutoff",
        expected_operational_cost="DB query",
        research_status=ResearchStatus.AVAILABLE,
        tags=("occupancy", "historical"),
    )
)

register(
    FeatureDefinition(
        name="recent_occupancy_trend",
        description="Slope of occupancy over the last 30 minutes (positive = filling)",
        source="occupancy_snapshots table",
        data_type=DataType.FLOAT,
        unit="pct_per_minute",
        update_cadence=timedelta(minutes=2),
        missing_value_policy=MissingPolicy.FILL_ZERO,
        leakage_risk="must use only readings before the target time",
        expected_operational_cost="negligible (derived from snapshots)",
        research_status=ResearchStatus.EXPERIMENTAL,
        tags=("occupancy", "derived"),
    )
)

register(
    FeatureDefinition(
        name="lot_capacity",
        description="Total number of parking spots in the lot",
        source="gis_layer_970",
        data_type=DataType.INT,
        unit="spots",
        update_cadence=timedelta(days=30),
        missing_value_policy=MissingPolicy.ABSTAIN,
        leakage_risk="none — static attribute",
        expected_operational_cost="negligible",
        research_status=ResearchStatus.AVAILABLE,
        tags=("lot_attribute",),
    )
)

register(
    FeatureDefinition(
        name="nearby_parking_availability",
        description="Average occupancy of parking lots within 500m radius",
        source="occupancy_snapshots + spatial join",
        data_type=DataType.FLOAT,
        unit="percent (0-100)",
        update_cadence=timedelta(minutes=5),
        missing_value_policy=MissingPolicy.FILL_MEAN,
        leakage_risk="must use only readings before the target time",
        expected_operational_cost="spatial query",
        research_status=ResearchStatus.EXPERIMENTAL,
        tags=("spatial", "occupancy"),
    )
)

register(
    FeatureDefinition(
        name="event_proximity",
        description="Whether a known event is occurring within 1km of the lot",
        source="event_calendar (not yet integrated)",
        data_type=DataType.BOOL,
        unit="boolean",
        update_cadence=timedelta(days=1),
        missing_value_policy=MissingPolicy.FILL_ZERO,
        leakage_risk="none — events are scheduled in advance",
        expected_operational_cost="external API or manual list",
        research_status=ResearchStatus.NOT_FEASIBLE,
        availability_timestamp="no event data source available yet",
        tags=("external", "events"),
    )
)

register(
    FeatureDefinition(
        name="road_closure_proximity",
        description="Whether a road closure exists within 500m of the lot",
        source="municipal_road_data (not yet integrated)",
        data_type=DataType.BOOL,
        unit="boolean",
        update_cadence=timedelta(hours=1),
        missing_value_policy=MissingPolicy.FILL_ZERO,
        leakage_risk="none — closures are announced in advance",
        expected_operational_cost="external API",
        research_status=ResearchStatus.NOT_FEASIBLE,
        availability_timestamp="no road closure data source available yet",
        tags=("external", "infrastructure"),
    )
)

register(
    FeatureDefinition(
        name="traffic_congestion",
        description="Traffic congestion level near the lot from routing provider",
        source="routing_api",
        data_type=DataType.FLOAT,
        unit="congestion_index (0-1)",
        update_cadence=timedelta(minutes=5),
        missing_value_policy=MissingPolicy.FILL_MEAN,
        leakage_risk="must use forecast/current, not future congestion",
        expected_operational_cost="routing API call (rate-limited, paid)",
        research_status=ResearchStatus.NOT_FEASIBLE,
        availability_timestamp="routing integration not available",
        tags=("external", "traffic"),
    )
)
