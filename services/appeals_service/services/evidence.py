"""DF-078: Appeal evidence management model.

Structured evidence model for parking fine appeals. Handles ticket documents,
user photographs, supporting explanations, and generated drafts. Ensures data
isolation and privacy.

Storage interfaces only — no actual file I/O (that is handled by services/storage.py).
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime


class EvidenceType(str, enum.Enum):
    TICKET_DOCUMENT = "ticket_document"
    USER_PHOTO = "user_photo"
    PAYMENT_RECEIPT = "payment_receipt"
    PERMIT_COPY = "permit_copy"
    APPEAL_DRAFT = "appeal_draft"
    MUNICIPAL_REFERENCE = "municipal_reference"
    USER_EXPLANATION = "user_explanation"


@dataclass(frozen=True)
class EvidenceItem:
    id: str
    appeal_id: str
    user_id: str
    evidence_type: EvidenceType
    description: str
    content_type: str = "application/octet-stream"
    created_at: datetime | None = None
    is_user_provided: bool = True


@dataclass
class EvidenceCollection:
    """All evidence for a single appeal, isolated by user_id."""

    appeal_id: str
    user_id: str
    items: list[EvidenceItem] = field(default_factory=list)

    def add(
        self,
        evidence_type: EvidenceType,
        description: str,
        content_type: str = "application/octet-stream",
        is_user_provided: bool = True,
    ) -> EvidenceItem:
        item = EvidenceItem(
            id=str(uuid.uuid4()),
            appeal_id=self.appeal_id,
            user_id=self.user_id,
            evidence_type=evidence_type,
            description=description,
            content_type=content_type,
            is_user_provided=is_user_provided,
        )
        self.items.append(item)
        return item

    def by_type(self, evidence_type: EvidenceType) -> list[EvidenceItem]:
        return [i for i in self.items if i.evidence_type == evidence_type]

    def user_provided(self) -> list[EvidenceItem]:
        return [i for i in self.items if i.is_user_provided]

    def system_generated(self) -> list[EvidenceItem]:
        return [i for i in self.items if not i.is_user_provided]


def validate_evidence_access(item: EvidenceItem, requesting_user_id: str) -> bool:
    """Prevent cross-user evidence access."""
    return item.user_id == requesting_user_id
