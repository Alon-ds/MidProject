"""Add isolated prediction data schema."""

from alembic import op

revision = "b8d7e4f90123"
down_revision = "a7c6d3e9f012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA prediction")
    op.execute("""
CREATE TABLE prediction.data_sources (
    source_key text PRIMARY KEY,
    endpoint text NOT NULL,
    category text NOT NULL,
    interval_seconds integer NOT NULL CHECK (interval_seconds > 0),
    enabled boolean NOT NULL DEFAULT false
)
    """)
    op.execute("""
CREATE TABLE prediction.ingestion_runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_key text NOT NULL REFERENCES prediction.data_sources(source_key),
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    status text NOT NULL CHECK (status IN ('running', 'success', 'failed'))
)
    """)
    op.execute("""
CREATE TABLE prediction.raw_records (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_key text NOT NULL REFERENCES prediction.data_sources(source_key),
    external_id text NOT NULL,
    payload_hash text NOT NULL,
    fetched_at timestamptz NOT NULL,
    payload jsonb NOT NULL,
    UNIQUE (source_key, external_id, payload_hash)
)
    """)
    op.execute("""
CREATE TABLE prediction.calendar_days (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_key text NOT NULL REFERENCES prediction.data_sources(source_key),
    local_date date NOT NULL,
    calendar_kind text NOT NULL,
    holiday_code text,
    known_at timestamptz NOT NULL,
    raw_record_id bigint REFERENCES prediction.raw_records(id)
)
    """)
    op.execute("CREATE INDEX calendar_lookup ON prediction.calendar_days(local_date, known_at)")
    op.execute("""
CREATE TABLE prediction.events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_key text NOT NULL REFERENCES prediction.data_sources(source_key),
    external_id text NOT NULL,
    title text NOT NULL,
    starts_at timestamptz NOT NULL,
    ends_at timestamptz CHECK (ends_at >= starts_at),
    latitude double precision CHECK (latitude BETWEEN -90 AND 90),
    longitude double precision CHECK (longitude BETWEEN -180 AND 180),
    attendance integer CHECK (attendance >= 0),
    known_at timestamptz NOT NULL,
    status text NOT NULL CHECK (status IN ('scheduled', 'cancelled', 'unknown')),
    raw_record_id bigint REFERENCES prediction.raw_records(id),
    UNIQUE (source_key, external_id, known_at)
)
    """)
    op.execute("CREATE INDEX events_lookup ON prediction.events(starts_at, known_at)")


def downgrade() -> None:
    # Drop in strict reverse-creation order to satisfy FK constraints.
    # prediction.events and prediction.calendar_days reference raw_records;
    # ingestion_runs and raw_records both reference data_sources.
    # Using CASCADE as a safety net for any residual FK paths.
    op.execute("DROP TABLE prediction.events CASCADE")
    op.execute("DROP TABLE prediction.calendar_days CASCADE")
    op.execute("DROP TABLE prediction.ingestion_runs CASCADE")
    op.execute("DROP TABLE prediction.raw_records CASCADE")
    op.execute("DROP TABLE prediction.data_sources CASCADE")
    op.execute("DROP SCHEMA prediction CASCADE")
