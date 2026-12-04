"""DF-077: Ticket validation engine tests."""

from datetime import date

from services.appeals_service.services.ticket_validation import (
    validate_amount,
    validate_authority,
    validate_fields,
    validate_payment_deadline,
    validate_ticket_number,
    validate_vehicle_plate,
    validate_violation_date,
    validate_violation_time,
)


class TestTicketNumber:
    def test_valid(self):
        assert validate_ticket_number("12345678") == []

    def test_too_short(self):
        issues = validate_ticket_number("123")
        assert len(issues) == 1
        assert issues[0].issue_type == "format"

    def test_letters(self):
        issues = validate_ticket_number("ABC123")
        assert len(issues) == 1

    def test_none(self):
        assert validate_ticket_number(None) == []

    def test_with_dashes(self):
        assert validate_ticket_number("123-456-78") == []


class TestVehiclePlate:
    def test_valid_7_digits(self):
        assert validate_vehicle_plate("1234567") == []

    def test_valid_8_digits(self):
        assert validate_vehicle_plate("12345678") == []

    def test_too_short(self):
        issues = validate_vehicle_plate("1234")
        assert len(issues) == 1

    def test_none(self):
        assert validate_vehicle_plate(None) == []


class TestViolationDate:
    def test_valid(self):
        assert validate_violation_date("2026-11-15", date(2026, 12, 1)) == []

    def test_future(self):
        issues = validate_violation_date("2027-01-01", date(2026, 12, 1))
        assert any(i.issue_type == "impossible" for i in issues)

    def test_very_old(self):
        issues = validate_violation_date("2024-01-01", date(2026, 12, 1))
        assert any(i.issue_type == "range" for i in issues)

    def test_bad_format(self):
        issues = validate_violation_date("15/11/2026")
        assert any(i.issue_type == "format" for i in issues)

    def test_none(self):
        assert validate_violation_date(None) == []


class TestViolationTime:
    def test_valid(self):
        assert validate_violation_time("14:30") == []

    def test_invalid_hour(self):
        issues = validate_violation_time("25:00")
        assert len(issues) == 1

    def test_bad_format(self):
        issues = validate_violation_time("2:30pm")
        assert len(issues) == 1


class TestAmount:
    def test_valid(self):
        assert validate_amount("250") == []

    def test_valid_decimal(self):
        assert validate_amount("250.00") == []

    def test_very_high(self):
        issues = validate_amount("15000")
        assert any(i.issue_type == "range" for i in issues)

    def test_zero(self):
        issues = validate_amount("0")
        assert any(i.issue_type == "range" for i in issues)


class TestAuthority:
    def test_known(self):
        assert validate_authority("tel_aviv") == []

    def test_unknown(self):
        issues = validate_authority("unknown_city")
        assert len(issues) == 1

    def test_none(self):
        assert validate_authority(None) == []


class TestPaymentDeadline:
    def test_valid(self):
        assert validate_payment_deadline("2027-02-15", "2026-11-15") == []

    def test_before_violation(self):
        issues = validate_payment_deadline("2026-10-01", "2026-11-15")
        assert any(i.issue_type == "conflict" for i in issues)

    def test_none_values(self):
        assert validate_payment_deadline(None, "2026-11-15") == []
        assert validate_payment_deadline("2027-02-15", None) == []


class TestValidateFields:
    def _make_field(self, value):
        return {"value": value, "confidence": 0.9, "uncertain": False}

    def test_valid_ticket(self):
        fields = {
            "ticket_number": self._make_field("12345678"),
            "vehicle_plate": self._make_field("1234567"),
            "violation_date": self._make_field("2026-11-15"),
            "violation_time": self._make_field("14:30"),
            "amount": self._make_field("250"),
            "authority": self._make_field("tel_aviv"),
        }
        result = validate_fields(fields, today=date(2026, 12, 1))
        assert result.is_valid

    def test_future_date_invalid(self):
        fields = {
            "violation_date": self._make_field("2027-06-01"),
        }
        result = validate_fields(fields, today=date(2026, 12, 1))
        assert not result.is_valid

    def test_empty_fields(self):
        result = validate_fields({})
        assert result.is_valid
        assert result.issues == []

    def test_conflicting_deadline(self):
        fields = {
            "violation_date": self._make_field("2026-11-15"),
            "payment_deadline": self._make_field("2026-10-01"),
        }
        result = validate_fields(fields, today=date(2026, 12, 1))
        assert any(i.issue_type == "conflict" for i in result.issues)
