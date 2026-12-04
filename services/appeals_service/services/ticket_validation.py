"""DF-077: Parking ticket field validation engine.

Validates extracted ticket fields using deterministic rules. Flags impossible
or conflicting values without silently correcting critical fields.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

TICKET_NUMBER_PATTERN = re.compile(r"^\d{5,15}$")
VEHICLE_PLATE_PATTERN = re.compile(r"^\d{5,8}$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_PATTERN = re.compile(r"^\d{2}:\d{2}$")
AMOUNT_PATTERN = re.compile(r"^\d+(\.\d{1,2})?$")


@dataclass(frozen=True)
class ValidationIssue:
    field_name: str
    issue_type: str  # format, range, conflict, duplicate, impossible
    message: str
    severity: str = "warning"  # warning | error


@dataclass
class ValidationResult:
    is_valid: bool
    issues: list[ValidationIssue] = field(default_factory=list)
    duplicate_of: str | None = None


def validate_ticket_number(value: str | None) -> list[ValidationIssue]:
    if value is None:
        return []
    cleaned = re.sub(r"[\s\-/]", "", value)
    if not TICKET_NUMBER_PATTERN.match(cleaned):
        return [ValidationIssue("ticket_number", "format", "Ticket number must be 5-15 digits")]
    return []


def validate_vehicle_plate(value: str | None) -> list[ValidationIssue]:
    if value is None:
        return []
    cleaned = re.sub(r"[\s\-]", "", value)
    if not VEHICLE_PLATE_PATTERN.match(cleaned):
        return [ValidationIssue("vehicle_plate", "format", "Vehicle plate must be 5-8 digits")]
    return []


def validate_violation_date(value: str | None, today: date | None = None) -> list[ValidationIssue]:
    if value is None:
        return []
    if not DATE_PATTERN.match(value):
        return [ValidationIssue("violation_date", "format", "Date must be YYYY-MM-DD")]
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return [ValidationIssue("violation_date", "format", "Invalid date")]
    issues: list[ValidationIssue] = []
    if today and parsed > today:
        issues.append(ValidationIssue("violation_date", "impossible", "Date is in the future"))
    if today and (today - parsed) > timedelta(days=365):
        issues.append(
            ValidationIssue(
                "violation_date", "range", "Date is more than a year ago", severity="warning"
            )
        )
    return issues


def validate_violation_time(value: str | None) -> list[ValidationIssue]:
    if value is None:
        return []
    if not TIME_PATTERN.match(value):
        return [ValidationIssue("violation_time", "format", "Time must be HH:MM")]
    h, m = int(value[:2]), int(value[3:5])
    if h > 23 or m > 59:
        return [ValidationIssue("violation_time", "impossible", "Invalid time")]
    return []


def validate_amount(value: str | None) -> list[ValidationIssue]:
    if value is None:
        return []
    cleaned = re.sub(r"[^\d.]", "", value)
    if not AMOUNT_PATTERN.match(cleaned):
        return [ValidationIssue("amount", "format", "Amount must be a number")]
    amount = float(cleaned)
    issues: list[ValidationIssue] = []
    if amount <= 0:
        issues.append(ValidationIssue("amount", "range", "Amount must be positive"))
    if amount > 10000:
        issues.append(
            ValidationIssue("amount", "range", "Amount unusually high", severity="warning")
        )
    return issues


def validate_authority(value: str | None) -> list[ValidationIssue]:
    if value is None:
        return []
    from services.appeals_service.services.rules import normalize_authority

    if normalize_authority(value) is None:
        return [
            ValidationIssue("authority", "range", f"Unknown authority: {value}", severity="warning")
        ]
    return []


def validate_payment_deadline(
    value: str | None, violation_date: str | None
) -> list[ValidationIssue]:
    if value is None or violation_date is None:
        return []
    if not DATE_PATTERN.match(value):
        return [ValidationIssue("payment_deadline", "format", "Date must be YYYY-MM-DD")]
    try:
        deadline = date.fromisoformat(value)
        vdate = date.fromisoformat(violation_date)
    except ValueError:
        return []
    if deadline < vdate:
        return [
            ValidationIssue(
                "payment_deadline", "conflict", "Payment deadline is before violation date"
            )
        ]
    return []


def validate_fields(
    fields: dict[str, dict[str, Any]],
    today: date | None = None,
) -> ValidationResult:
    """Validate all extracted ticket fields. Returns issues without modifying fields."""

    def _val(name: str) -> str | None:
        f = fields.get(name)
        if f is None:
            return None
        return f.get("value")

    issues: list[ValidationIssue] = []
    issues.extend(validate_ticket_number(_val("ticket_number")))
    issues.extend(validate_vehicle_plate(_val("vehicle_plate")))
    issues.extend(validate_violation_date(_val("violation_date"), today))
    issues.extend(validate_violation_time(_val("violation_time")))
    issues.extend(validate_amount(_val("amount")))
    issues.extend(validate_authority(_val("authority")))
    issues.extend(validate_payment_deadline(_val("payment_deadline"), _val("violation_date")))

    has_errors = any(i.severity == "error" for i in issues)
    has_impossible = any(i.issue_type == "impossible" for i in issues)

    return ValidationResult(
        is_valid=not has_errors and not has_impossible,
        issues=issues,
    )
