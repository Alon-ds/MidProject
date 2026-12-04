"""DF-078: Evidence management tests."""

from services.appeals_service.services.evidence import (
    EvidenceCollection,
    EvidenceType,
    validate_evidence_access,
)


class TestEvidenceCollection:
    def test_add_item(self):
        col = EvidenceCollection(appeal_id="A1", user_id="U1")
        item = col.add(EvidenceType.TICKET_DOCUMENT, "Parking ticket scan")
        assert item.appeal_id == "A1"
        assert item.user_id == "U1"
        assert len(col.items) == 1

    def test_by_type(self):
        col = EvidenceCollection(appeal_id="A1", user_id="U1")
        col.add(EvidenceType.TICKET_DOCUMENT, "Ticket")
        col.add(EvidenceType.USER_PHOTO, "Photo of signage")
        col.add(EvidenceType.USER_PHOTO, "Photo of meter")
        assert len(col.by_type(EvidenceType.USER_PHOTO)) == 2
        assert len(col.by_type(EvidenceType.TICKET_DOCUMENT)) == 1

    def test_user_provided_vs_system(self):
        col = EvidenceCollection(appeal_id="A1", user_id="U1")
        col.add(EvidenceType.TICKET_DOCUMENT, "Ticket", is_user_provided=True)
        col.add(EvidenceType.APPEAL_DRAFT, "Generated draft", is_user_provided=False)
        assert len(col.user_provided()) == 1
        assert len(col.system_generated()) == 1

    def test_access_control(self):
        col = EvidenceCollection(appeal_id="A1", user_id="U1")
        item = col.add(EvidenceType.TICKET_DOCUMENT, "Ticket")
        assert validate_evidence_access(item, "U1")
        assert not validate_evidence_access(item, "U2")
