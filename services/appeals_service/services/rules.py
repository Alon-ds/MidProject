"""Small, deterministic rules corpus for appeals (FR-16: route and deadline checked against the
authority). Every rule the draft cites comes from these files, never from a model."""

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import cache
from pathlib import Path

RULES_DIR = Path(__file__).resolve().parent.parent / "rules"
DEADLINE_DAYS = 90
DEADLINE_SOON_DAYS = 14


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    text: str
    source: str  # file name, shown to the user as the citation's origin


@dataclass(frozen=True)
class Authority:
    key: str
    name: str
    route_rule: str
    aliases: tuple[str, ...]


AUTHORITIES: dict[str, Authority] = {
    a.key: a
    for a in (
        Authority(
            "tel_aviv",
            "עיריית תל אביב-יפו",
            "tlv-route",
            ("תל אביב", "תל-אביב", 'ת"א', "tel aviv", "tel-aviv", "tlv"),
        ),
        Authority("jerusalem", "עיריית ירושלים", "jlm-route", ("ירושלים", "jerusalem")),
        Authority("haifa", "עיריית חיפה", "hfa-route", ("חיפה", "haifa")),
        Authority("ramat_gan", "עיריית רמת גן", "rg-route", ("רמת גן", "רמת-גן", "ramat gan")),
    )
}


@dataclass(frozen=True)
class Ground:
    key: str
    label: str
    rule_id: str
    facts_question: str
    evidence_hint: str
    keywords: tuple[str, ...] = field(default_factory=tuple)


GROUNDS: dict[str, Ground] = {
    g.key: g
    for g in (
        Ground(
            "signage_unclear",
            "השילוט במקום היה חסר, מוסתר או לא ברור",
            "gen-signage",
            "מה בדיוק היה לא ברור בשילוט? (למשל: התמרור היה מוסתר על ידי עץ)",
            "צילום של השילוט מהמקום",
            ("שילוט", "תמרור", "סימון", "אדום לבן", "אסור"),
        ),
        Ground(
            "paid",
            "שילמתי עבור החניה בזמן הדוח",
            "gen-payment",
            "באיזו דרך שילמת, ובאילו שעות? (למשל: אפליקציית פנגו, 10:05 עד 12:00)",
            "אישור תשלום מהאפליקציה",
            ("תשלום", "לא שולם", "הסדר", "כחול לבן", "חניה בתשלום"),
        ),
        Ground(
            "permit",
            "היה לי תו חניה אזורי או תג נכה בתוקף",
            "gen-permit",
            "איזה תו היה לך, לאיזה אזור, ועד מתי הוא בתוקף?",
            "צילום התו ותוקפו",
            ("תו", "אזורי", "נכה", "תושב"),
        ),
        Ground(
            "not_driver",
            "הרכב לא היה בחזקתי בזמן הדוח",
            "gen-not-driver",
            "מה קרה לרכב? (למשל: נמכר בתאריך מסוים, נגנב)",
            "אישור העברת בעלות או אישור משטרה",
            (),
        ),
        Ground(
            "details_error",
            "יש בדוח פרטים שגויים",
            "gen-details",
            "איזה פרט בדוח שגוי, ומה הפרט הנכון?",
            "רישיון רכב או מסמך שמראה את הפרט הנכון",
            (),
        ),
        Ground(
            "emergency",
            "חניתי כך בגלל מצב חירום",
            "gen-emergency",
            "מה היה מצב החירום, ומתי?",
            "מסמך שמתעד את האירוע",
            (),
        ),
    )
}

_HEADER = re.compile(r"^## \[(?P<id>[a-z0-9-]+)\] (?P<title>.+)$")


def _parse(path: Path) -> list[Rule]:
    out: list[Rule] = []
    current: tuple[str, str] | None = None
    body: list[str] = []
    for line in [*path.read_text(encoding="utf-8").splitlines(), "## [end] end"]:
        m = _HEADER.match(line)
        if m:
            if current:
                out.append(Rule(current[0], current[1], "\n".join(body).strip(), path.name))
            current, body = (m["id"], m["title"].strip()), []
        elif current:
            body.append(line)
    return out


@cache
def load_rules() -> dict[str, Rule]:
    return {r.id: r for path in sorted(RULES_DIR.glob("*.md")) for r in _parse(path)}


def normalize_authority(raw: str | None) -> str | None:
    """Map free text (from the ticket or the user) to a known authority key, or None."""
    if not raw:
        return None
    value = raw.strip().lower()
    if value in AUTHORITIES:
        return value
    for a in AUTHORITIES.values():
        if a.name.lower() in value or any(alias in value for alias in a.aliases):
            return a.key
    return None


@dataclass(frozen=True)
class DeadlineCheck:
    deadline: date
    days_left: int
    status: str  # "ok" | "soon" | "passed"
    rule_id: str = "gen-deadline"


def check_deadline(violation_date: date, today: date) -> DeadlineCheck:
    deadline = violation_date + timedelta(days=DEADLINE_DAYS)
    days_left = (deadline - today).days
    if days_left < 0:
        status = "passed"
    elif days_left <= DEADLINE_SOON_DAYS:
        status = "soon"
    else:
        status = "ok"
    return DeadlineCheck(deadline, days_left, status)


def relevant_rules(authority: str | None, reason: str | None, ground: str | None) -> list[Rule]:
    """Rules to show/cite: the authority's route, the deadline, the chosen ground's rule, and any
    ground rules whose keywords appear in the violation reason."""
    rules = load_rules()
    ids: list[str] = []
    if authority in AUTHORITIES:
        ids.append(AUTHORITIES[authority].route_rule)
    ids += ["gen-deadline", "gen-cancel-grounds"]
    if ground in GROUNDS:
        ids.append(GROUNDS[ground].rule_id)
    text = (reason or "").lower()
    for g in GROUNDS.values():
        if any(k in text for k in g.keywords):
            ids.append(g.rule_id)
    return [rules[i] for i in dict.fromkeys(ids) if i in rules]
