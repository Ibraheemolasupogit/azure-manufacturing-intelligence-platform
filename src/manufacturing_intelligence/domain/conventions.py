"""Cross-cutting industrial contract conventions (versioning, time, nullability)."""

from __future__ import annotations

INDUSTRIAL_DOMAIN_CONTRACT_VERSION = "1.0.0"
"""Version of the typed industrial domain layer (UPGRADE-M03)."""

RAW_DATASET_SCHEMA_VERSION = "1.0.0"
"""Schema version carried in `data_generation.schemas.SCHEMA_VERSION` and raw metadata."""

SUPPORTED_RAW_SCHEMA_VERSIONS = frozenset({RAW_DATASET_SCHEMA_VERSION})
"""Raw dataset schema versions accepted without migration."""

TIMESTAMP_CONVENTION = (
    "Event timestamps are ISO-8601 at rest in UTC; use a trailing Z or explicit +00:00 offset."
)
# Reserved for ingestion-time metadata (distinct from event time). Not in Hist M2 raw.
INGESTION_TIMESTAMP_FIELD = "ingested_at"

MISSING_VALUE_NULLABLE_FIELDS = frozenset({"expiry_date", "defect_category"})
"""Portfolio-raw fields that may be null or empty string in accepted records."""

SCHEMA_VERSIONING_POLICY = (
    "Non-breaking: new optional fields, extended categorical domains, new logical entities. "
    "Breaking: removed fields, narrowed domains, or primary-key changes (requires migration)."
)
