import uuid
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field

from services.shared.schemas.booking import UTCDatetime

DISCLAIMER = (
    "Just4Park לא שולחת את הבקשה בשמך. המערכת ממלאת את הטופס בדפדפן שלך, ואתה בודק ולוחץ על "
    "שליחה בעצמך. אין התחייבות שהדוח יבוטל, והתוכן אינו ייעוץ משפטי."
)


class FieldOut(BaseModel):
    value: Any = None
    confidence: float
    uncertain: bool
    problem: str | None = None
    source: Literal["extracted", "user"]


class FieldsUpdate(BaseModel):
    """The user's reviewed values. Every field sent here counts as confirmed by the user."""

    ticket_number: str = Field(min_length=5, max_length=15, pattern=r"^\d+$")
    authority: str = Field(min_length=1, max_length=100)
    violation_date: date
    violation_reason: str = Field(min_length=1, max_length=500)
    vehicle_plate: str | None = Field(default=None, max_length=20)
    location: str | None = Field(default=None, max_length=200)
    amount: str | None = Field(default=None, max_length=20)


class AnswersUpdate(BaseModel):
    ground: str = Field(min_length=1, max_length=50)
    facts: str = Field(default="", max_length=2000)
    evidence: str = Field(default="", max_length=500)


class DraftEdit(BaseModel):
    body: str = Field(min_length=20, max_length=10000)


class ApproveRequest(BaseModel):
    draft_id: uuid.UUID
    text_hash: str = Field(min_length=64, max_length=64)


class AutofillRequest(BaseModel):
    text_hash: str = Field(min_length=64, max_length=64)
    target: Literal["demo", "authority"] = "demo"
    # "I approve opening the authority's form filled with this text; I will press send myself."
    confirm: bool
    # Used only to fill the form; never stored.
    full_name: str | None = Field(default=None, max_length=100)
    id_number: str | None = Field(default=None, pattern=r"^\d{5,9}$")


class MarkSubmittedRequest(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=200)
    # Evidence: the confirmation number the authority's site showed after the user pressed send.
    confirmation_number: str = Field(min_length=3, max_length=64)
    confirm: bool


class RuleOut(BaseModel):
    id: str
    title: str
    text: str
    source: str


class QuestionOut(BaseModel):
    key: str
    text: str
    blocking: bool


class DeadlineOut(BaseModel):
    deadline: date
    days_left: int
    status: Literal["ok", "soon", "passed"]


class ReviewOut(BaseModel):
    deadline: DeadlineOut | None
    route: RuleOut | None
    rules: list[RuleOut]
    questions: list[QuestionOut]
    warnings: list[str]
    can_draft: bool


class CitationOut(BaseModel):
    id: str
    title: str
    source: str
    quote: str


class DraftOut(BaseModel):
    id: uuid.UUID
    version: int
    body: str
    text_hash: str
    citations: list[CitationOut]
    edited_by_user: bool
    approved: bool
    unfilled_placeholders: list[str]


class DocumentOut(BaseModel):
    content_type: str
    size_bytes: int
    uploaded_at: UTCDatetime
    purge_after: UTCDatetime
    deleted: bool


class AppealOut(BaseModel):
    id: uuid.UUID
    status: str
    fields: dict[str, FieldOut]
    ground: str | None
    facts: str | None
    evidence: str | None
    review: ReviewOut
    draft: DraftOut | None
    document: DocumentOut | None
    extraction_ok: bool
    autofill_target: str | None
    autofill_sites: list[str]
    submission_reference: str | None
    submitted_at: UTCDatetime | None
    created_at: UTCDatetime
    disclaimer: str = DISCLAIMER


class AppealSummary(BaseModel):
    id: uuid.UUID
    status: str
    ticket_number: str | None
    authority: str | None
    violation_date: date | None
    created_at: UTCDatetime
    submission_reference: str | None


class Option(BaseModel):
    key: str
    label: str


class AppealsMeta(BaseModel):
    grounds: list[Option]
    authorities: list[Option]
    disclaimer: str = DISCLAIMER
