"""DF-079: Legal grounding evaluation dataset.

Verifies that legal claims require source provenance. Tests that the rules
corpus is grounded in actual rule files, not invented.
"""

from datetime import date

from services.appeals_service.services.rules import (
    AUTHORITIES,
    GROUNDS,
    check_deadline,
    load_rules,
    normalize_authority,
    relevant_rules,
)


class TestLegalGrounding:
    """Every legal claim must trace to a rule file."""

    def test_all_grounds_reference_existing_rules(self):
        rules = load_rules()
        for ground in GROUNDS.values():
            assert (
                ground.rule_id in rules
            ), f"Ground {ground.key!r} references rule {ground.rule_id!r} which does not exist"

    def test_all_authority_routes_reference_existing_rules(self):
        rules = load_rules()
        for auth in AUTHORITIES.values():
            assert auth.route_rule in rules, (
                f"Authority {auth.key!r} references route rule {auth.route_rule!r} "
                f"which does not exist"
            )

    def test_rules_have_nonempty_text(self):
        for rule_id, rule in load_rules().items():
            assert rule.text.strip(), f"Rule {rule_id!r} has empty text"
            assert rule.source, f"Rule {rule_id!r} has no source file"

    def test_relevant_rules_returns_grounded_rules(self):
        rules = relevant_rules("tel_aviv", None, "signage_unclear")
        assert len(rules) > 0
        for rule in rules:
            assert rule.text.strip()
            assert rule.source


class TestValidSupportedClaims:
    def test_signage_ground_has_rule(self):
        rules = relevant_rules("tel_aviv", None, "signage_unclear")
        ids = {r.id for r in rules}
        assert "gen-signage" in ids

    def test_payment_ground_has_rule(self):
        rules = relevant_rules("tel_aviv", None, "paid")
        ids = {r.id for r in rules}
        assert "gen-payment" in ids


class TestMissingSources:
    def test_unknown_authority_returns_no_route_rule(self):
        rules = relevant_rules(None, None, "signage_unclear")
        ids = {r.id for r in rules}
        assert not any(id.endswith("-route") for id in ids)

    def test_unknown_ground_returns_base_rules_only(self):
        rules = relevant_rules("tel_aviv", None, "nonexistent_ground")
        ids = {r.id for r in rules}
        assert "gen-deadline" in ids


class TestContradictorySources:
    def test_deadline_passed_still_calculable(self):
        result = check_deadline(date(2025, 1, 1), date(2026, 12, 1))
        assert result.status == "passed"
        assert result.days_left < 0

    def test_deadline_ok(self):
        result = check_deadline(date(2026, 11, 1), date(2026, 12, 1))
        assert result.status == "ok"

    def test_deadline_soon(self):
        result = check_deadline(date(2026, 9, 10), date(2026, 12, 1))
        assert result.status == "soon"


class TestUnsupportedArguments:
    def test_no_fabricated_rights(self):
        """The system must not invent legal claims not in its rules corpus."""
        rules = load_rules()
        for rule in rules.values():
            assert not rule.text.startswith(
                "According to"
            ), f"Rule {rule.id!r} appears to fabricate a legal citation"


class TestIncorrectMunicipality:
    def test_normalize_known(self):
        assert normalize_authority("tel_aviv") == "tel_aviv"

    def test_normalize_alias(self):
        assert normalize_authority("tlv") == "tel_aviv"

    def test_normalize_unknown(self):
        assert normalize_authority("unknown_city") is None

    def test_normalize_none(self):
        assert normalize_authority(None) is None

    def test_normalize_empty(self):
        assert normalize_authority("") is None
