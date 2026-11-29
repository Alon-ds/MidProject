import inspect
import re
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx
from langchain_core.tools import StructuredTool
from pydantic import create_model

from services.ai_service.agent.context import AgentContext
from services.ai_service.agent.places import TEL_AVIV_PLACES
from services.ai_service.rag.retriever import RetrievalResult, retrieve
from services.public_lots_service.services import ranking
from services.shared.config import settings
from services.shared.models import LotStatus
from services.shared.schemas.search import RankedOption

__all__ = ["TEL_AVIV_PLACES", "build_tools", "ToolOutput"]

ISRAEL_TZ = ZoneInfo("Asia/Jerusalem")
HTTP_TIMEOUT_S = 10.0
MAX_RADIUS_M = 5000
NEUTRAL_PRICE_NORM = 0.5  # lot without a published tariff: neither cheap nor expensive
ERROR_PREFIX = "שגיאה"

# (text for the LLM, artifact: {"sources": [...], "pending_action": {...}})
ToolOutput = tuple[str, dict[str, Any]]

STATUS_HE: dict[LotStatus, str] = {
    LotStatus.AVAILABLE: "פנוי",
    LotStatus.LIMITED: "מקומות מוגבלים",
    LotStatus.FULL: "מלא",
    LotStatus.CLOSED: "סגור",
    LotStatus.UNKNOWN: "אין נתון זמינות",
}
DAYS_HE = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת"]
PACKAGE_HE = {"hourly": "שעתית", "daily": "יומית", "nightly": "לילית"}


class ToolError(Exception):
    """A failure the LLM should hear about as a short Hebrew message."""


def _error(message: str) -> ToolOutput:
    return f"{ERROR_PREFIX}: {message}", {}


def _parse_dt(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ToolError(f"פורמט זמן לא תקין '{value}', נדרש ISO 8601") from exc
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=ISRAEL_TZ)


def _time_range(start_at: str, end_at: str) -> tuple[datetime, datetime]:
    start, end = _parse_dt(start_at), _parse_dt(end_at)
    if end <= start:
        raise ToolError("זמן הסיום חייב להיות אחרי זמן ההתחלה")
    return start, end


_LOT_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _safe_lot_id(value: str) -> str:
    """LLM-supplied ids go into a URL path: allowlist first, then percent-encode."""
    if not _LOT_ID.fullmatch(value):
        raise ToolError("מזהה החניון לא תקין")
    return quote(value, safe="")


def _parse_uuid(value: str, what: str) -> str:
    try:
        return str(uuid.UUID(value))
    except ValueError as exc:
        raise ToolError(f"{what} לא תקין") from exc


class _Downstream:
    """httpx wrapper: forwards the caller's Authorization and maps failures to ToolError."""

    def __init__(self, ctx: AgentContext) -> None:
        self._ctx = ctx

    async def request(
        self, service: str, base_url: str, method: str, path: str, **kwargs: Any
    ) -> Any:
        async with httpx.AsyncClient(
            base_url=base_url,
            timeout=HTTP_TIMEOUT_S,
            transport=self._ctx.transport,
            headers={"Authorization": self._ctx.authorization},
        ) as client:
            try:
                resp = await client.request(method, path, **kwargs)
            except httpx.HTTPError as exc:
                raise ToolError(f"השירות {service} אינו זמין כרגע") from exc
        if resp.status_code >= 400:
            raise ToolError(self._describe(service, resp))
        return resp.json()

    @staticmethod
    def _describe(service: str, resp: httpx.Response) -> str:
        if resp.status_code == 404:
            return f"{service}: הפריט המבוקש לא נמצא"
        if resp.status_code in (401, 403):
            return f"{service}: אין הרשאה לבצע את הפעולה"
        if resp.status_code >= 500:
            return f"השירות {service} אינו זמין כרגע"
        try:
            detail = resp.json()["error"]["message"]
        except (ValueError, KeyError, TypeError):
            detail = f"HTTP {resp.status_code}"
        return f"{service}: הבקשה נדחתה ({detail})"


def _freshness_note(lot: dict[str, Any]) -> str:
    if lot["source"] == "none":
        return "אין נתון זמינות"
    minutes = lot.get("freshness_minutes")
    age = f" (לפני {round(minutes)} דקות)" if minutes is not None else ""
    if lot["is_stale"]:
        return ""  # staleness is stated inline with the status
    if lot["source"] == "forecast":
        return "תחזית היסטורית, לא נתון חי"
    if lot["source"] == "sample":
        return "נתוני דוגמה (דמו), לא נתון אמיתי"
    return f"נתון עדכני{age}"


def _lot_line(rank: int, lot: dict[str, Any], opt: RankedOption) -> str:
    status = LotStatus(lot["status"])
    if lot["source"] == "none":
        status = LotStatus.UNKNOWN
    status_text = STATUS_HE[status]
    if lot["is_stale"] and status is not LotStatus.UNKNOWN:
        minutes = lot.get("freshness_minutes")
        age = f"לפני {round(minutes)} דקות, " if minutes is not None else ""
        status_text += f" ({age}נתון לא עדכני)"
    price = (
        f"₪{lot['tariff_day']:g} לשעה (יום)"
        if lot.get("tariff_day") is not None
        else "אין נתון תעריף"
    )
    note = _freshness_note(lot)
    return (
        f"{rank}. [חניון ציבורי] {lot['name']} (id={lot['id']}) | מרחק {opt.distance_m:.0f} מ' | "
        f"סטטוס: {status_text} | {note + ' | ' if note else ''}תעריף: {price} | "
        f"ציון {ranking.score(opt):.2f}"
    )


def _listing_line(rank: int, item: dict[str, Any], opt: RankedOption) -> str:
    package = PACKAGE_HE.get(item["package_type"], item["package_type"])
    return (
        f"{rank}. [חניה פרטית] (listing_id={item['id']}) | מרחק {opt.distance_m:.0f} מ' | "
        f"סטטוס: זמינה בחלון הזמן המבוקש (לפי הזמינות שהבעלים פרסם) | חבילה {package} | "
        f"מחיר כולל ₪{item['total']} | גישה: {item['access_type']} | ציון {ranking.score(opt):.2f}"
    )


def build_tools(ctx: AgentContext) -> dict[str, StructuredTool]:
    api = _Downstream(ctx)
    lots_url, market_url = settings.PUBLIC_LOTS_SERVICE_URL, settings.MARKETPLACE_SERVICE_URL

    async def search_parking(
        destination_lat: float,
        destination_lon: float,
        start_at: str,
        end_at: str,
        radius_m: int = 800,
        max_price: float | None = None,
    ) -> ToolOutput:
        start, end = _time_range(start_at, end_at)
        radius_m = max(1, min(radius_m, MAX_RADIUS_M))  # downstream services cap at 5 km
        # `at` lets the lots service use its forecast when the arrival is well in the future
        base_params = {"lat": destination_lat, "lon": destination_lon, "radius_m": radius_m}
        lot_params = {**base_params, "at": start.isoformat()}
        listing_params: dict[str, Any] = {
            **base_params,
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
        }
        if max_price is not None:
            listing_params["max_price"] = max_price

        failures: list[str] = []
        lots: list[dict[str, Any]] = []
        listings: list[dict[str, Any]] = []
        try:
            data = await api.request(
                "החניונים הציבוריים", lots_url, "GET", "/v1/lots/search", params=lot_params
            )
            lots = data["lots"]
        except ToolError as exc:
            failures.append(f"חניונים ציבוריים: {exc} (לא זמין, אין נתונים עליהם)")
        try:
            listings = await api.request(
                "שוק החניות הפרטיות",
                market_url,
                "GET",
                "/v1/listings/search",
                params=listing_params,
            )
        except ToolError as exc:
            failures.append(f"חניות פרטיות: {exc} (לא זמין, אין נתונים עליהן)")
        if len(failures) == 2:
            return _error("שני מקורות החיפוש אינם זמינים כרגע. " + " ".join(failures))

        if max_price is not None:
            # lots search has no price filter; drop only lots whose known tariff exceeds the cap
            lots = [x for x in lots if x.get("tariff_day") is None or x["tariff_day"] <= max_price]

        max_tariff = max((x["tariff_day"] or 0.0 for x in lots), default=0.0)
        max_total = max((float(x["total"]) for x in listings), default=0.0)
        entries: list[tuple[RankedOption, str, dict[str, Any]]] = []
        for lot in lots:
            lot_status = LotStatus(lot["status"]) if lot["source"] != "none" else LotStatus.UNKNOWN
            tariff = lot.get("tariff_day")
            opt = RankedOption(
                availability=ranking.availability(lot_status, lot["confidence"], lot["is_stale"]),
                price_norm=tariff / max_tariff
                if tariff is not None and max_tariff
                else NEUTRAL_PRICE_NORM,
                distance_norm=min((lot["distance_m"] or 0.0) / radius_m, 1.0),
                preference_fit=ranking.DEFAULT_PREFERENCE_FIT,
                freshness_minutes=lot["freshness_minutes"]
                if lot["freshness_minutes"] is not None
                else 1e6,
                distance_m=lot["distance_m"] or 0.0,
                lot_id=lot["id"],
                kind="public_lot",
            )
            entries.append((opt, "lot", lot))
        for item in listings:
            # a listing is only returned when its published window covers the request
            opt = RankedOption(
                availability=ranking.availability(LotStatus.AVAILABLE, 1.0),
                price_norm=float(item["total"]) / max_total if max_total else 0.0,
                distance_norm=min(item["distance_m"] / radius_m, 1.0),
                preference_fit=ranking.DEFAULT_PREFERENCE_FIT,
                freshness_minutes=0.0,
                distance_m=item["distance_m"],
                lot_id=item["id"],
                kind="private_listing",
            )
            entries.append((opt, "listing", item))

        by_id = {(o.kind, o.lot_id): (k, row) for o, k, row in entries}
        ranked = ranking.rank([o for o, _, _ in entries])
        lines: list[str] = []
        sources: list[str] = []
        for n, opt in enumerate(ranked, start=1):
            kind, row = by_id[(opt.kind, opt.lot_id)]
            if kind == "lot":
                lines.append(_lot_line(n, row, opt))
                sources.append(f"lot:{row['id']}")
            else:
                lines.append(_listing_line(n, row, opt))
                sources.append(f"listing:{row['id']}")
        header = f"תוצאות חיפוש ({len(ranked)} אפשרויות, מהטובה לפחות טובה):"
        if not ranked:
            header = "לא נמצאו אפשרויות חניה בטווח הנתון."
        footer = (["הערה: " + " ".join(failures)] if failures else []) + [
            "זמינות מוצגת רק כפי שמופיעה לעיל; אין לשער זמינות עבור 'אין נתון זמינות'."
        ]
        return "\n".join([header, *lines, *footer]), {"sources": sources}

    async def get_tariff_rules(lot_id: str = "", lot_name: str = "") -> ToolOutput:
        if not lot_id and not lot_name:
            raise ToolError("יש לציין מזהה חניון או שם חניון")
        parts: list[str] = []
        sources: list[str] = []
        if lot_id:
            lot = await api.request(
                "החניונים הציבוריים", lots_url, "GET", f"/v1/lots/{_safe_lot_id(lot_id)}"
            )
            day, night = lot.get("tariff_day"), lot.get("tariff_night")
            parts.append(
                f"חניון {lot['name']} (id={lot['id']}): "
                f"תעריף יום: {f'₪{day:g} לשעה' if day is not None else 'אין נתון'}; "
                f"תעריף לילה: {f'₪{night:g} לשעה' if night is not None else 'אין נתון'}."
            )
            sources.append(f"lot:{lot['id']}")
            query = f"{lot['name']} תעריף שעות פעילות"
        else:
            query = f"{lot_name} תעריף שעות פעילות"
        result: RetrievalResult | None = None
        try:
            if ctx.retriever is not None:
                result = await ctx.retriever(query)
            else:
                result = await retrieve(query)
        except Exception:
            parts.append("מאגר המסמכים אינו זמין כרגע, לכן אין מידע על שעות פעילות וכללים.")
        else:
            if result.chunks:
                for chunk in result.chunks:
                    parts.append(f"מתוך המסמך {chunk.source}: {chunk.text}")
                    if chunk.source not in sources:
                        sources.append(chunk.source)
            else:
                parts.append(
                    "אין מידע על שעות פעילות וכללים במאגר המסמכים עבור חניון זה (אין נתון)."
                )
        return "\n".join(parts), {"sources": sources}

    async def get_routine() -> ToolOutput:
        routines = await api.request(
            "שירות המשתמשים", settings.USER_SERVICE_URL, "GET", "/v1/routines"
        )
        if not routines:
            return "אין שגרה שמורה למשתמש.", {"sources": ["user-routines"]}
        lines = [
            f"- {r['label'] or 'ללא שם'}: יום {DAYS_HE[r['day_of_week']]} ב-{r['departure_time']}, "
            f"יעד {r['destination_lat']}, {r['destination_lon']}"
            for r in routines
        ]
        return "השגרה השמורה של המשתמש:\n" + "\n".join(lines), {"sources": ["user-routines"]}

    async def get_quote(listing_id: str, start_at: str, end_at: str) -> ToolOutput:
        listing = _parse_uuid(listing_id, "מזהה החניה")
        start, end = _time_range(start_at, end_at)
        quote = await api.request(
            "שוק החניות הפרטיות",
            market_url,
            "POST",
            "/v1/quotes",
            json={"listing_id": listing, "start_at": start.isoformat(), "end_at": end.isoformat()},
        )
        text = (
            f"הצעת מחיר (quote_id={quote['id']}): חניה {quote['listing_id']}, "
            f'{quote["start_at"]} עד {quote["end_at"]}, סה"כ ₪{quote["total"]}. '
            f"תקפה עד {quote['expires_at']}. ההצעה אינה הזמנה; נדרש אישור מפורש של המשתמש."
        )
        return text, {"sources": [f"listing:{listing}"]}

    async def create_hold(quote_id: str) -> ToolOutput:
        quote = _parse_uuid(quote_id, "מזהה הצעת המחיר")
        # Autonomous booking is a non-goal: no POST /v1/bookings here. The UI asks the user
        # to confirm and then calls the marketplace directly.
        return (
            "ההזמנה הוכנה וממתינה לאישור מפורש של המשתמש בממשק. עדיין לא בוצעה הזמנה. "
            "בקש מהמשתמש לאשר.",
            {"pending_action": {"type": "confirm_booking", "quote_id": quote}},
        )

    def wrap(fn: Callable[..., Awaitable[ToolOutput]]) -> Callable[..., Awaitable[ToolOutput]]:
        async def safe(**kwargs: Any) -> ToolOutput:
            try:
                return await fn(**kwargs)
            except ToolError as exc:
                return _error(str(exc))
            except Exception:
                return _error("אירעה תקלה בלתי צפויה בכלי")

        safe.__name__ = fn.__name__
        return safe

    places = ", ".join(TEL_AVIV_PLACES)
    specs: list[tuple[Callable[..., Awaitable[ToolOutput]], str]] = [
        (
            search_parking,
            "חיפוש חניה ליד יעד: חניונים ציבוריים וחניות פרטיות, מדורגים. "
            "destination_lat/lon: קואורדינטות היעד (מקומות מוכרים: " + places + "). "
            "radius_m: רדיוס במטרים. start_at/end_at: זמנים ב-ISO 8601 (שעון ישראל). "
            "max_price: תקרת מחיר אופציונלית.",
        ),
        (
            get_tariff_rules,
            "תעריפים, שעות פעילות וכללים של חניון. lot_id: מזהה החניון (אם ידוע, מתוצאות "
            "חיפוש); lot_name: שם החניון לחיפוש במאגר המסמכים.",
        ),
        (get_routine, "שגרת הנסיעות השמורה של המשתמש המחובר."),
        (
            get_quote,
            "הצעת מחיר לחניה פרטית. listing_id: מזהה החניה (listing_id מתוצאות החיפוש). "
            "start_at/end_at ב-ISO 8601. ההצעה אינה הזמנה.",
        ),
        (
            create_hold,
            "מכין הזמנה לאישור המשתמש (אינו מבצע הזמנה). quote_id: מזהה הצעת המחיר "
            "מ-get_quote. השתמש רק אחרי שהמשתמש ביקש להזמין.",
        ),
    ]
    return {
        fn.__name__: StructuredTool.from_function(
            coroutine=wrap(fn),
            name=fn.__name__,
            description=desc,
            args_schema=_schema_of(fn),
            response_format="content_and_artifact",
        )
        for fn, desc in specs
    }


def _schema_of(fn: Callable[..., Any]) -> type:
    """Pydantic args schema derived from the original function signature (not the wrapper)."""
    fields: dict[str, Any] = {}
    for name, param in inspect.signature(fn).parameters.items():
        default = ... if param.default is inspect.Parameter.empty else param.default
        fields[name] = (param.annotation, default)
    return create_model(f"{fn.__name__}_args", **fields)
