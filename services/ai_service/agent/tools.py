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
from services.ai_service.rag.retriever import retrieve
from services.public_lots_service.services import ranking
from services.shared.config import settings
from services.shared.models import LotStatus
from services.shared.schemas.search import RankedOption

__all__ = ["TEL_AVIV_PLACES", "build_tools", "ToolOutput"]

ISRAEL_TZ = ZoneInfo("Asia/Jerusalem")
HTTP_TIMEOUT_S = 10.0
MAX_RADIUS_M = 5000
NEUTRAL_PRICE_NORM = 0.5  # lot without a published tariff: neither cheap nor expensive
ERROR_PREFIX = "\u05e9\u05d2\u05d9\u05d0\u05d4"

# (text for the LLM, artifact: {"sources": [...], "pending_action": {...}})
ToolOutput = tuple[str, dict[str, Any]]

STATUS_HE: dict[LotStatus, str] = {
    LotStatus.AVAILABLE: "\u05e4\u05e0\u05d5\u05d9",
    LotStatus.LIMITED: "\u05de\u05e7\u05d5\u05de\u05d5\u05ea \u05de\u05d5\u05d2\u05d1\u05dc\u05d9\u05dd",
    LotStatus.FULL: "\u05de\u05dc\u05d0",
    LotStatus.CLOSED: "\u05e1\u05d2\u05d5\u05e8",
    LotStatus.UNKNOWN: "\u05d0\u05d9\u05df \u05e0\u05ea\u05d5\u05df \u05d6\u05de\u05d9\u05e0\u05d5\u05ea",
}
DAYS_HE = [
    "\u05e8\u05d0\u05e9\u05d5\u05df",
    "\u05e9\u05e0\u05d9",
    "\u05e9\u05dc\u05d9\u05e9\u05d9",
    "\u05e8\u05d1\u05d9\u05e2\u05d9",
    "\u05d7\u05de\u05d9\u05e9\u05d9",
    "\u05e9\u05d9\u05e9\u05d9",
    "\u05e9\u05d1\u05ea",
]
PACKAGE_HE = {
    "hourly": "\u05e9\u05e2\u05ea\u05d9\u05ea",
    "daily": "\u05d9\u05d5\u05de\u05d9\u05ea",
    "nightly": "\u05dc\u05d9\u05dc\u05d9\u05ea",
}


class ToolError(Exception):
    """A failure the LLM should hear about as a short Hebrew message."""


def _error(message: str) -> ToolOutput:
    return f"{ERROR_PREFIX}: {message}", {}


def _parse_dt(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ToolError(
            f"\u05e4\u05d5\u05e8\u05de\u05d8 \u05d6\u05de\u05df \u05dc\u05d0 \u05ea\u05e7\u05d9\u05df '{value}', \u05e0\u05d3\u05e8\u05e9 ISO 8601"
        ) from exc
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=ISRAEL_TZ)


def _time_range(start_at: str, end_at: str) -> tuple[datetime, datetime]:
    start, end = _parse_dt(start_at), _parse_dt(end_at)
    if end <= start:
        raise ToolError(
            "\u05d6\u05de\u05df \u05d4\u05e1\u05d9\u05d5\u05dd \u05d7\u05d9\u05d9\u05d1 \u05dc\u05d4\u05d9\u05d5\u05ea \u05d0\u05d7\u05e8\u05d9 \u05d6\u05de\u05df \u05d4\u05d4\u05ea\u05d7\u05dc\u05d4"
        )
    return start, end


_LOT_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _safe_lot_id(value: str) -> str:
    """LLM-supplied ids go into a URL path: allowlist first, then percent-encode."""
    if not _LOT_ID.fullmatch(value):
        raise ToolError(
            "\u05de\u05d6\u05d4\u05d4 \u05d4\u05d7\u05e0\u05d9\u05d5\u05df \u05dc\u05d0 \u05ea\u05e7\u05d9\u05df"
        )
    return quote(value, safe="")


def _parse_uuid(value: str, what: str) -> str:
    try:
        return str(uuid.UUID(value))
    except ValueError as exc:
        raise ToolError(f"{what} \u05dc\u05d0 \u05ea\u05e7\u05d9\u05df") from exc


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
                raise ToolError(
                    f"\u05d4\u05e9\u05d9\u05e8\u05d5\u05ea {service} \u05d0\u05d9\u05e0\u05d5 \u05d6\u05de\u05d9\u05df \u05db\u05e8\u05d2\u05e2"
                ) from exc
        if resp.status_code >= 400:
            raise ToolError(self._describe(service, resp))
        return resp.json()

    @staticmethod
    def _describe(service: str, resp: httpx.Response) -> str:
        if resp.status_code == 404:
            return f"{service}: \u05d4\u05e4\u05e8\u05d9\u05d8 \u05d4\u05de\u05d1\u05d5\u05e7\u05e9 \u05dc\u05d0 \u05e0\u05de\u05e6\u05d0"
        if resp.status_code in (401, 403):
            return f"{service}: \u05d0\u05d9\u05df \u05d4\u05e8\u05e9\u05d0\u05d4 \u05dc\u05d1\u05e6\u05e2 \u05d0\u05ea \u05d4\u05e4\u05e2\u05d5\u05dc\u05d4"
        if resp.status_code >= 500:
            return f"\u05d4\u05e9\u05d9\u05e8\u05d5\u05ea {service} \u05d0\u05d9\u05e0\u05d5 \u05d6\u05de\u05d9\u05df \u05db\u05e8\u05d2\u05e2"
        try:
            detail = resp.json()["error"]["message"]
        except (ValueError, KeyError, TypeError):
            detail = f"HTTP {resp.status_code}"
        return (
            f"{service}: \u05d4\u05d1\u05e7\u05e9\u05d4 \u05e0\u05d3\u05d7\u05ea\u05d4 ({detail})"
        )


def _freshness_note(lot: dict[str, Any]) -> str:
    if lot["source"] == "none":
        return "\u05d0\u05d9\u05df \u05e0\u05ea\u05d5\u05df \u05d6\u05de\u05d9\u05e0\u05d5\u05ea"
    minutes = lot.get("freshness_minutes")
    age = (
        f" (\u05dc\u05e4\u05e0\u05d9 {round(minutes)} \u05d3\u05e7\u05d5\u05ea)"
        if minutes is not None
        else ""
    )
    if lot["is_stale"]:
        return ""  # staleness is stated inline with the status
    if lot["source"] == "forecast":
        return "\u05ea\u05d7\u05d6\u05d9\u05ea \u05d4\u05d9\u05e1\u05d8\u05d5\u05e8\u05d9\u05ea, \u05dc\u05d0 \u05e0\u05ea\u05d5\u05df \u05d7\u05d9"
    if lot["source"] == "sample":
        return "\u05e0\u05ea\u05d5\u05e0\u05d9 \u05d3\u05d5\u05d2\u05de\u05d4 (\u05d3\u05de\u05d5), \u05dc\u05d0 \u05e0\u05ea\u05d5\u05df \u05d0\u05de\u05d9\u05ea\u05d9"
    return f"\u05e0\u05ea\u05d5\u05df \u05e2\u05d3\u05db\u05e0\u05d9{age}"


def _lot_line(rank: int, lot: dict[str, Any], opt: RankedOption) -> str:
    status = LotStatus(lot["status"])
    if lot["source"] == "none":
        status = LotStatus.UNKNOWN
    status_text = STATUS_HE[status]
    if lot["is_stale"] and status is not LotStatus.UNKNOWN:
        minutes = lot.get("freshness_minutes")
        age = (
            f"\u05dc\u05e4\u05e0\u05d9 {round(minutes)} \u05d3\u05e7\u05d5\u05ea, "
            if minutes is not None
            else ""
        )
        status_text += (
            f" ({age}\u05e0\u05ea\u05d5\u05df \u05dc\u05d0 \u05e2\u05d3\u05db\u05e0\u05d9)"
        )
    price = (
        f"₪{lot['tariff_day']:g} \u05dc\u05e9\u05e2\u05d4 (\u05d9\u05d5\u05dd)"
        if lot.get("tariff_day") is not None
        else "\u05d0\u05d9\u05df \u05e0\u05ea\u05d5\u05df \u05ea\u05e2\u05e8\u05d9\u05e3"
    )
    note = _freshness_note(lot)
    return (
        f"{rank}. [\u05d7\u05e0\u05d9\u05d5\u05df \u05e6\u05d9\u05d1\u05d5\u05e8\u05d9] {lot['name']} (id={lot['id']}) | \u05de\u05e8\u05d7\u05e7 {opt.distance_m:.0f} \u05de' | "
        f"\u05e1\u05d8\u05d8\u05d5\u05e1: {status_text} | {note + ' | ' if note else ''}\u05ea\u05e2\u05e8\u05d9\u05e3: {price} | "
        f"\u05e6\u05d9\u05d5\u05df {ranking.score(opt):.2f}"
    )


def _listing_line(rank: int, item: dict[str, Any], opt: RankedOption) -> str:
    package = PACKAGE_HE.get(item["package_type"], item["package_type"])
    return (
        f"{rank}. [\u05d7\u05e0\u05d9\u05d4 \u05e4\u05e8\u05d8\u05d9\u05ea] (listing_id={item['id']}) | \u05de\u05e8\u05d7\u05e7 {opt.distance_m:.0f} \u05de' | "
        f"\u05e1\u05d8\u05d8\u05d5\u05e1: \u05d6\u05de\u05d9\u05e0\u05d4 \u05d1\u05d7\u05dc\u05d5\u05df \u05d4\u05d6\u05de\u05df \u05d4\u05de\u05d1\u05d5\u05e7\u05e9 (\u05dc\u05e4\u05d9 \u05d4\u05d6\u05de\u05d9\u05e0\u05d5\u05ea \u05e9\u05d4\u05d1\u05e2\u05dc\u05d9\u05dd \u05e4\u05e8\u05e1\u05dd) | \u05d7\u05d1\u05d9\u05dc\u05d4 {package} | "
        f"\u05de\u05d7\u05d9\u05e8 \u05db\u05d5\u05dc\u05dc ₪{item['total']} | \u05d2\u05d9\u05e9\u05d4: {item['access_type']} | \u05e6\u05d9\u05d5\u05df {ranking.score(opt):.2f}"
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
                "\u05d4\u05d7\u05e0\u05d9\u05d5\u05e0\u05d9\u05dd \u05d4\u05e6\u05d9\u05d1\u05d5\u05e8\u05d9\u05d9\u05dd",
                lots_url,
                "GET",
                "/v1/lots/search",
                params=lot_params,
            )
            lots = data["lots"]
        except ToolError as exc:
            failures.append(
                f"\u05d7\u05e0\u05d9\u05d5\u05e0\u05d9\u05dd \u05e6\u05d9\u05d1\u05d5\u05e8\u05d9\u05d9\u05dd: {exc} (\u05dc\u05d0 \u05d6\u05de\u05d9\u05df, \u05d0\u05d9\u05df \u05e0\u05ea\u05d5\u05e0\u05d9\u05dd \u05e2\u05dc\u05d9\u05d4\u05dd)"
            )
        try:
            listings = await api.request(
                "\u05e9\u05d5\u05e7 \u05d4\u05d7\u05e0\u05d9\u05d5\u05ea \u05d4\u05e4\u05e8\u05d8\u05d9\u05d5\u05ea",
                market_url,
                "GET",
                "/v1/listings/search",
                params=listing_params,
            )
        except ToolError as exc:
            failures.append(
                f"\u05d7\u05e0\u05d9\u05d5\u05ea \u05e4\u05e8\u05d8\u05d9\u05d5\u05ea: {exc} (\u05dc\u05d0 \u05d6\u05de\u05d9\u05df, \u05d0\u05d9\u05df \u05e0\u05ea\u05d5\u05e0\u05d9\u05dd \u05e2\u05dc\u05d9\u05d4\u05df)"
            )
        if len(failures) == 2:
            return _error(
                "\u05e9\u05e0\u05d9 \u05de\u05e7\u05d5\u05e8\u05d5\u05ea \u05d4\u05d7\u05d9\u05e4\u05d5\u05e9 \u05d0\u05d9\u05e0\u05dd \u05d6\u05de\u05d9\u05e0\u05d9\u05dd \u05db\u05e8\u05d2\u05e2. "
                + " ".join(failures)
            )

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
        header = f"\u05ea\u05d5\u05e6\u05d0\u05d5\u05ea \u05d7\u05d9\u05e4\u05d5\u05e9 ({len(ranked)} \u05d0\u05e4\u05e9\u05e8\u05d5\u05d9\u05d5\u05ea, \u05de\u05d4\u05d8\u05d5\u05d1\u05d4 \u05dc\u05e4\u05d7\u05d5\u05ea \u05d8\u05d5\u05d1\u05d4):"
        if not ranked:
            header = "\u05dc\u05d0 \u05e0\u05de\u05e6\u05d0\u05d5 \u05d0\u05e4\u05e9\u05e8\u05d5\u05d9\u05d5\u05ea \u05d7\u05e0\u05d9\u05d4 \u05d1\u05d8\u05d5\u05d5\u05d7 \u05d4\u05e0\u05ea\u05d5\u05df."
        footer = (["\u05d4\u05e2\u05e8\u05d4: " + " ".join(failures)] if failures else []) + [
            "\u05d6\u05de\u05d9\u05e0\u05d5\u05ea \u05de\u05d5\u05e6\u05d2\u05ea \u05e8\u05e7 \u05db\u05e4\u05d9 \u05e9\u05de\u05d5\u05e4\u05d9\u05e2\u05d4 \u05dc\u05e2\u05d9\u05dc; \u05d0\u05d9\u05df \u05dc\u05e9\u05e2\u05e8 \u05d6\u05de\u05d9\u05e0\u05d5\u05ea \u05e2\u05d1\u05d5\u05e8 '\u05d0\u05d9\u05df \u05e0\u05ea\u05d5\u05df \u05d6\u05de\u05d9\u05e0\u05d5\u05ea'."
        ]
        return "\n".join([header, *lines, *footer]), {"sources": sources}

    async def get_tariff_rules(lot_id: str) -> ToolOutput:
        parts: list[str] = []
        sources: list[str] = []
        lot = await api.request(
            "\u05d4\u05d7\u05e0\u05d9\u05d5\u05e0\u05d9\u05dd \u05d4\u05e6\u05d9\u05d1\u05d5\u05e8\u05d9\u05d9\u05dd",
            lots_url,
            "GET",
            f"/v1/lots/{_safe_lot_id(lot_id)}",
        )
        fields = (
            ("day tariff", lot.get("tariff_day_text"), lot.get("tariff_day")),
            ("night tariff", lot.get("tariff_night_text"), lot.get("tariff_night")),
            ("daily tariff", lot.get("tariff_daily_text"), lot.get("tariff_daily")),
        )
        tariffs = [
            f"{label}: {raw if raw else (f'₪{numeric:g}' if numeric is not None else 'no data')}"
            for label, raw, numeric in fields
        ]
        parts.append(
            f"Live public-lots API record for {lot['name']} (id={lot['id']}): "
            + "; ".join(tariffs)
            + f"; opening hours: {lot.get('opening_hours') or 'no data'}; "
            + f"tariff notes: {lot.get('tariff_notes') or 'no data'}."
        )
        sources.append(f"lot:{lot['id']}")
        return "\n".join(parts), {"sources": sources}

    async def search_legal_guidance(question: str) -> ToolOutput:
        """Retrieve sourced parking-property guidance without making a legal determination."""
        try:
            result = (
                await ctx.retriever(question, source_prefix="legal/", require_citations=True)
                if ctx.retriever is not None
                else await retrieve(
                    question,
                    source_prefix="legal/",
                    require_citations=True,
                    min_score=-1,
                )
            )
        except Exception:
            return _error("The legal document index is unavailable right now")
        legal_chunks = [
            chunk
            for chunk in result.chunks
            if chunk.source.startswith("legal/") and chunk.citations
        ]
        if not legal_chunks:
            return (
                "No supporting source was found in the legal document index. "
                "Do not infer that the rental is permitted. Obtain a current land registry "
                "extract, condominium order, plan and bylaws, plus any relevant agreement.",
                {"sources": []},
            )
        sources = list(dict.fromkeys(chunk.source for chunk in legal_chunks))
        evidence = "\n".join(
            f"Source {chunk.source}: {chunk.text}\nOfficial sources for this evidence: "
            + ", ".join(chunk.citations)
            for chunk in legal_chunks
        )
        citations = list(dict.fromkeys(url for chunk in legal_chunks for url in chunk.citations))
        limitations = (
            "This is sourced general information, not a legal determination for a specific "
            "building. An address alone is insufficient. Verify the current land registry "
            "extract, condominium order, plan and bylaws, ownership or attachment of the "
            "parking space, private agreements, and planning or permit restrictions."
        )
        return f"{evidence}\n{limitations}", {"sources": [*sources, *citations]}

    async def get_routine() -> ToolOutput:
        routines = await api.request(
            "\u05e9\u05d9\u05e8\u05d5\u05ea \u05d4\u05de\u05e9\u05ea\u05de\u05e9\u05d9\u05dd",
            settings.USER_SERVICE_URL,
            "GET",
            "/v1/routines",
        )
        if not routines:
            return (
                "\u05d0\u05d9\u05df \u05e9\u05d2\u05e8\u05d4 \u05e9\u05de\u05d5\u05e8\u05d4 \u05dc\u05de\u05e9\u05ea\u05de\u05e9.",
                {"sources": ["user-routines"]},
            )
        lines = [
            f"- {r['label'] or '\u05dc\u05dc\u05d0 \u05e9\u05dd'}: \u05d9\u05d5\u05dd {DAYS_HE[r['day_of_week']]} \u05d1-{r['departure_time']}, "
            f"\u05d9\u05e2\u05d3 {r['destination_lat']}, {r['destination_lon']}"
            for r in routines
        ]
        return (
            "\u05d4\u05e9\u05d2\u05e8\u05d4 \u05d4\u05e9\u05de\u05d5\u05e8\u05d4 \u05e9\u05dc \u05d4\u05de\u05e9\u05ea\u05de\u05e9:\n"
            + "\n".join(lines),
            {"sources": ["user-routines"]},
        )

    async def get_quote(listing_id: str, start_at: str, end_at: str) -> ToolOutput:
        listing = _parse_uuid(listing_id, "\u05de\u05d6\u05d4\u05d4 \u05d4\u05d7\u05e0\u05d9\u05d4")
        start, end = _time_range(start_at, end_at)
        quote = await api.request(
            "\u05e9\u05d5\u05e7 \u05d4\u05d7\u05e0\u05d9\u05d5\u05ea \u05d4\u05e4\u05e8\u05d8\u05d9\u05d5\u05ea",
            market_url,
            "POST",
            "/v1/quotes",
            json={"listing_id": listing, "start_at": start.isoformat(), "end_at": end.isoformat()},
        )
        text = (
            f"\u05d4\u05e6\u05e2\u05ea \u05de\u05d7\u05d9\u05e8 (quote_id={quote['id']}): \u05d7\u05e0\u05d9\u05d4 {quote['listing_id']}, "
            f'{quote["start_at"]} \u05e2\u05d3 {quote["end_at"]}, \u05e1\u05d4"\u05db ₪{quote["total"]}. '
            f"\u05ea\u05e7\u05e4\u05d4 \u05e2\u05d3 {quote['expires_at']}. \u05d4\u05d4\u05e6\u05e2\u05d4 \u05d0\u05d9\u05e0\u05d4 \u05d4\u05d6\u05de\u05e0\u05d4; \u05e0\u05d3\u05e8\u05e9 \u05d0\u05d9\u05e9\u05d5\u05e8 \u05de\u05e4\u05d5\u05e8\u05e9 \u05e9\u05dc \u05d4\u05de\u05e9\u05ea\u05de\u05e9."
        )
        return text, {"sources": [f"listing:{listing}"]}

    async def create_hold(quote_id: str) -> ToolOutput:
        quote = _parse_uuid(
            quote_id,
            "\u05de\u05d6\u05d4\u05d4 \u05d4\u05e6\u05e2\u05ea \u05d4\u05de\u05d7\u05d9\u05e8",
        )
        # Autonomous booking is a non-goal: no POST /v1/bookings here. The UI asks the user
        # to confirm and then calls the marketplace directly.
        return (
            "\u05d4\u05d4\u05d6\u05de\u05e0\u05d4 \u05d4\u05d5\u05db\u05e0\u05d4 \u05d5\u05de\u05de\u05ea\u05d9\u05e0\u05d4 \u05dc\u05d0\u05d9\u05e9\u05d5\u05e8 \u05de\u05e4\u05d5\u05e8\u05e9 \u05e9\u05dc \u05d4\u05de\u05e9\u05ea\u05de\u05e9 \u05d1\u05de\u05de\u05e9\u05e7. \u05e2\u05d3\u05d9\u05d9\u05df \u05dc\u05d0 \u05d1\u05d5\u05e6\u05e2\u05d4 \u05d4\u05d6\u05de\u05e0\u05d4. "
            "\u05d1\u05e7\u05e9 \u05de\u05d4\u05de\u05e9\u05ea\u05de\u05e9 \u05dc\u05d0\u05e9\u05e8.",
            {"pending_action": {"type": "confirm_booking", "quote_id": quote}},
        )

    def wrap(fn: Callable[..., Awaitable[ToolOutput]]) -> Callable[..., Awaitable[ToolOutput]]:
        async def safe(**kwargs: Any) -> ToolOutput:
            try:
                return await fn(**kwargs)
            except ToolError as exc:
                return _error(str(exc))
            except Exception:
                return _error(
                    "\u05d0\u05d9\u05e8\u05e2\u05d4 \u05ea\u05e7\u05dc\u05d4 \u05d1\u05dc\u05ea\u05d9 \u05e6\u05e4\u05d5\u05d9\u05d4 \u05d1\u05db\u05dc\u05d9"
                )

        safe.__name__ = fn.__name__
        return safe

    places = ", ".join(TEL_AVIV_PLACES)
    specs: list[tuple[Callable[..., Awaitable[ToolOutput]], str]] = [
        (
            search_parking,
            "\u05d7\u05d9\u05e4\u05d5\u05e9 \u05d7\u05e0\u05d9\u05d4 \u05dc\u05d9\u05d3 \u05d9\u05e2\u05d3: \u05d7\u05e0\u05d9\u05d5\u05e0\u05d9\u05dd \u05e6\u05d9\u05d1\u05d5\u05e8\u05d9\u05d9\u05dd \u05d5\u05d7\u05e0\u05d9\u05d5\u05ea \u05e4\u05e8\u05d8\u05d9\u05d5\u05ea, \u05de\u05d3\u05d5\u05e8\u05d2\u05d9\u05dd. "
            "destination_lat/lon: \u05e7\u05d5\u05d0\u05d5\u05e8\u05d3\u05d9\u05e0\u05d8\u05d5\u05ea \u05d4\u05d9\u05e2\u05d3 (\u05de\u05e7\u05d5\u05de\u05d5\u05ea \u05de\u05d5\u05db\u05e8\u05d9\u05dd: "
            + places
            + "). "
            "radius_m: \u05e8\u05d3\u05d9\u05d5\u05e1 \u05d1\u05de\u05d8\u05e8\u05d9\u05dd. start_at/end_at: \u05d6\u05de\u05e0\u05d9\u05dd \u05d1-ISO 8601 (\u05e9\u05e2\u05d5\u05df \u05d9\u05e9\u05e8\u05d0\u05dc). "
            "max_price: \u05ea\u05e7\u05e8\u05ea \u05de\u05d7\u05d9\u05e8 \u05d0\u05d5\u05e4\u05e6\u05d9\u05d5\u05e0\u05dc\u05d9\u05ea.",
        ),
        (
            get_tariff_rules,
            "Current tariffs, tariff notes, and opening hours from the live public-lots API. "
            "lot_id: required live lot identifier from search_parking. Never use static "
            "documents for current prices or opening hours.",
        ),
        (
            search_legal_guidance,
            "Search the sourced legal and regulatory document index for questions about "
            "renting a private or shared parking space, condominium or common-property rights, "
            "building-specific evidence, planning restrictions, permits, and Tel Aviv rules. "
            "question: include the address and known ownership or building-document facts. "
            "This tool provides evidence and missing-document requirements, not legal advice.",
        ),
        (
            get_routine,
            "\u05e9\u05d2\u05e8\u05ea \u05d4\u05e0\u05e1\u05d9\u05e2\u05d5\u05ea \u05d4\u05e9\u05de\u05d5\u05e8\u05d4 \u05e9\u05dc \u05d4\u05de\u05e9\u05ea\u05de\u05e9 \u05d4\u05de\u05d7\u05d5\u05d1\u05e8.",
        ),
        (
            get_quote,
            "\u05d4\u05e6\u05e2\u05ea \u05de\u05d7\u05d9\u05e8 \u05dc\u05d7\u05e0\u05d9\u05d4 \u05e4\u05e8\u05d8\u05d9\u05ea. listing_id: \u05de\u05d6\u05d4\u05d4 \u05d4\u05d7\u05e0\u05d9\u05d4 (listing_id \u05de\u05ea\u05d5\u05e6\u05d0\u05d5\u05ea \u05d4\u05d7\u05d9\u05e4\u05d5\u05e9). "
            "start_at/end_at \u05d1-ISO 8601. \u05d4\u05d4\u05e6\u05e2\u05d4 \u05d0\u05d9\u05e0\u05d4 \u05d4\u05d6\u05de\u05e0\u05d4.",
        ),
        (
            create_hold,
            "\u05de\u05db\u05d9\u05df \u05d4\u05d6\u05de\u05e0\u05d4 \u05dc\u05d0\u05d9\u05e9\u05d5\u05e8 \u05d4\u05de\u05e9\u05ea\u05de\u05e9 (\u05d0\u05d9\u05e0\u05d5 \u05de\u05d1\u05e6\u05e2 \u05d4\u05d6\u05de\u05e0\u05d4). quote_id: \u05de\u05d6\u05d4\u05d4 \u05d4\u05e6\u05e2\u05ea \u05d4\u05de\u05d7\u05d9\u05e8 "
            "\u05de-get_quote. \u05d4\u05e9\u05ea\u05de\u05e9 \u05e8\u05e7 \u05d0\u05d7\u05e8\u05d9 \u05e9\u05d4\u05de\u05e9\u05ea\u05de\u05e9 \u05d1\u05d9\u05e7\u05e9 \u05dc\u05d4\u05d6\u05de\u05d9\u05df.",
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
