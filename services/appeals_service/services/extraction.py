"""Ticket field extraction with a vision model (FR-15).

The model only reads the ticket: it returns each field with a confidence. Server-side checks then
lower confidence for values that fail validation, and any field that is missing or below
``UNCERTAIN_BELOW`` is marked uncertain so the UI asks the user to check it."""

import base64
import re
from datetime import date
from typing import Any, Protocol

from services.appeals_service.services import clock
from services.appeals_service.services.rules import normalize_authority
from services.shared.config import settings

UNCERTAIN_BELOW = 0.8
FIELDS = (
    "ticket_number",
    "authority",
    "violation_date",
    "violation_reason",
    "vehicle_plate",
    "location",
    "amount",
)
REQUIRED_FIELDS = ("ticket_number", "authority", "violation_date", "violation_reason")

FieldMap = dict[str, dict[str, Any]]


class Extractor(Protocol):
    async def extract(self, content_type: str, data: bytes) -> dict[str, Any]:
        """Return the raw model output: {field: {"value": str | None, "confidence": float}}."""
        ...


_TOOL = {
    "name": "record_ticket_fields",
    "description": "Record the fields read from an Israeli parking ticket image or PDF.",
    "input_schema": {
        "type": "object",
        "properties": {
            name: {
                "type": "object",
                "properties": {
                    "value": {"type": ["string", "null"]},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
                "required": ["value", "confidence"],
            }
            for name in FIELDS
        },
        "required": list(FIELDS),
    },
}

_PROMPT = """זהו צילום או קובץ PDF של דוח חניה ישראלי. קרא ממנו את השדות הבאים, כפי שהם כתובים בדוח:
- ticket_number: מספר הדוח (ספרות בלבד)
- authority: הרשות שהנפיקה את הדוח (למשל עיריית תל אביב-יפו)
- violation_date: תאריך העבירה בפורמט YYYY-MM-DD
- violation_reason: תיאור העבירה או סעיף העבירה, כפי שכתוב
- vehicle_plate: מספר הרכב
- location: מקום העבירה
- amount: סכום הקנס בשקלים (מספר בלבד)

כללים: אל תנחש ואל תשלים מידע שלא כתוב בדוח. אם שדה לא קריא או לא קיים, החזר value=null.
confidence הוא מספר בין 0 ל-1 שמבטא עד כמה אתה בטוח שקראת את הערך נכון.
החזר את התשובה רק דרך הכלי record_ticket_fields."""


class AnthropicExtractor:
    def __init__(self, model: str | None = None) -> None:
        from anthropic import AsyncAnthropic

        self._client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY or None)
        self._model = model or settings.ANTHROPIC_MODEL

    async def extract(self, content_type: str, data: bytes) -> dict[str, Any]:
        b64 = base64.standard_b64encode(data).decode()
        source = {"type": "base64", "media_type": content_type, "data": b64}
        block: dict[str, Any] = (
            {"type": "document", "source": source}
            if content_type == "application/pdf"
            else {"type": "image", "source": source}
        )
        create: Any = self._client.messages.create  # payload is built as plain dicts
        msg = await create(
            model=self._model,
            max_tokens=1024,
            tools=[_TOOL],
            tool_choice={"type": "tool", "name": _TOOL["name"]},
            messages=[{"role": "user", "content": [block, {"type": "text", "text": _PROMPT}]}],
        )
        for part in msg.content:
            if part.type == "tool_use" and part.name == _TOOL["name"]:
                return dict(part.input)  # type: ignore[arg-type]
        return {}


_extractor: Extractor | None = None


def get_extractor() -> Extractor:
    global _extractor
    if _extractor is None:
        _extractor = AnthropicExtractor()
    return _extractor


def set_extractor(extractor: Extractor | None) -> None:
    """Tests inject a fake; None restores the default."""
    global _extractor
    _extractor = extractor


def _clean(raw: Any) -> tuple[str | None, float]:
    if not isinstance(raw, dict):
        return None, 0.0
    value = raw.get("value")
    value = str(value).strip() if value not in (None, "") else None
    try:
        conf = float(raw.get("confidence", 0.0))
    except (TypeError, ValueError):
        conf = 0.0
    return value, max(0.0, min(1.0, conf))


def _validate(
    name: str, value: str | None, conf: float, today: date
) -> tuple[Any, float, str | None]:
    """Normalize one field. Returns (value, confidence, problem)."""
    if value is None:
        return None, 0.0, "missing"
    if name == "ticket_number":
        digits = re.sub(r"[\s\-/]", "", value)
        if not re.fullmatch(r"\d{5,15}", digits):
            return value, min(conf, 0.3), "format"
        return digits, conf, None
    if name == "authority":
        key = normalize_authority(value)
        if key is None:
            return value, min(conf, 0.4), "unknown_authority"
        return key, conf, None
    if name == "violation_date":
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            return value, min(conf, 0.3), "format"
        if parsed > today:
            return parsed.isoformat(), min(conf, 0.3), "future_date"
        return parsed.isoformat(), conf, None
    if name == "amount":
        num = re.sub(r"[^\d.]", "", value)
        if not num:
            return value, min(conf, 0.3), "format"
        return num, conf, None
    return value, conf, None


def build_fields(raw: dict[str, Any]) -> FieldMap:
    today = clock.utcnow().date()
    out: FieldMap = {}
    for name in FIELDS:
        value, conf = _clean(raw.get(name))
        value, conf, problem = _validate(name, value, conf, today)
        out[name] = {
            "value": value,
            "confidence": round(conf, 2),
            "uncertain": value is None or conf < UNCERTAIN_BELOW,
            "problem": problem,
            "source": "extracted",
        }
    return out


def empty_fields(problem: str = "extraction_failed") -> FieldMap:
    return {
        name: {
            "value": None,
            "confidence": 0.0,
            "uncertain": True,
            "problem": problem,
            "source": "extracted",
        }
        for name in FIELDS
    }


async def extract_fields(content_type: str, data: bytes) -> tuple[FieldMap, bool]:
    """(fields, ok). On any model failure the user fills the fields in by hand."""
    try:
        raw = await get_extractor().extract(content_type, data)
    except Exception:  # noqa: BLE001 - any model/network failure falls back to manual entry
        return empty_fields(), False
    if not raw:
        return empty_fields(), False
    return build_fields(raw), True
