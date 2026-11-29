"""Clarification questions and the appeal letter (FR-16).

The letter is assembled from a fixed Hebrew template. Its facts come only from fields the user
confirmed and text the user typed; its grounds only from the closed list in ``rules.GROUNDS``;
its citations only from the rules corpus. Nothing here calls a model, so nothing can be invented."""

import hashlib
import re
from dataclasses import dataclass
from datetime import date
from typing import Any

from services.appeals_service.services.rules import (
    AUTHORITIES,
    GROUNDS,
    DeadlineCheck,
    Rule,
    check_deadline,
    load_rules,
    relevant_rules,
)

PLACEHOLDER = re.compile(r"\[[^\]]*(שם|תעודת זהות|השלם)[^\]]*\]")
NAME_PLACEHOLDER = "[שם מלא]"
ID_PLACEHOLDER = "[מספר תעודת זהות]"


@dataclass(frozen=True)
class Question:
    key: str
    text: str
    blocking: bool


@dataclass(frozen=True)
class Review:
    deadline: DeadlineCheck | None
    route: Rule | None
    rules: list[Rule]
    questions: list[Question]
    warnings: list[str]

    @property
    def can_draft(self) -> bool:
        return not any(q.blocking for q in self.questions)


def text_hash(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _value(fields: dict[str, Any], name: str) -> Any:
    return (fields.get(name) or {}).get("value")


def review(
    fields: dict[str, Any],
    ground: str | None,
    user_facts: str | None,
    answers: dict[str, Any],
    today: date,
) -> Review:
    questions: list[Question] = []
    warnings: list[str] = []
    labels = {
        "ticket_number": "מספר הדוח",
        "authority": "הרשות שהנפיקה את הדוח",
        "violation_date": "תאריך העבירה",
        "violation_reason": "סיבת הדוח",
    }
    for name, label in labels.items():
        if not _value(fields, name):
            questions.append(Question(f"field:{name}", f"חסר {label}. אנא השלם אותו בטופס.", True))
        elif (fields.get(name) or {}).get("uncertain"):
            questions.append(
                Question(f"field:{name}", f"{label} סומן כלא ודאי. אנא בדוק ותקן אם צריך.", True)
            )

    authority = _value(fields, "authority")
    route = None
    if authority in AUTHORITIES:
        route = load_rules().get(AUTHORITIES[authority].route_rule)
    elif authority:
        warnings.append(
            "אין לנו כללים לרשות הזו. יש לבדוק מול הרשות את דרך ההגשה ואת המועד לפני השליחה."
        )

    deadline = None
    raw_date = _value(fields, "violation_date")
    if raw_date:
        try:
            deadline = check_deadline(date.fromisoformat(str(raw_date)), today)
        except ValueError:
            deadline = None
        if deadline and deadline.status == "passed":
            questions.append(
                Question(
                    "deadline",
                    f"המועד המחושב להגשת בקשה לביטול ({deadline.deadline:%d/%m/%Y}) עבר. "
                    "אם קיבלת את הדוח מאוחר יותר מתאריך העבירה, בדוק את המועד מול הרשות.",
                    True,
                )
            )
        elif deadline and deadline.status == "soon":
            warnings.append(f"נותרו {deadline.days_left} ימים בלבד עד המועד המחושב להגשה.")

    if ground not in GROUNDS:
        questions.append(Question("ground", "על איזה נימוק מבוססת הבקשה?", True))
    else:
        g = GROUNDS[ground]
        if not (user_facts or "").strip():
            questions.append(Question("facts", g.facts_question, True))
        if not str(answers.get("evidence") or "").strip():
            questions.append(
                Question(
                    "evidence",
                    f"איזו ראיה תוכל לצרף? (למשל: {g.evidence_hint}). אם אין, כתוב 'אין'.",
                    False,
                )
            )

    rules = relevant_rules(authority, _value(fields, "violation_reason"), ground)
    return Review(deadline, route, rules, questions, warnings)


def _first_sentence(text: str) -> str:
    m = re.match(r"(.+?[.!?])(\s|$)", text.replace("\n", " "))
    return (m.group(1) if m else text).strip()


def build_draft(
    fields: dict[str, Any],
    ground: str,
    user_facts: str,
    answers: dict[str, Any],
    today: date,
) -> tuple[str, list[dict[str, str]]]:
    """Return (letter body, citations). Caller must check ``review(...).can_draft`` first."""
    g = GROUNDS[ground]
    rules = load_rules()
    authority = _value(fields, "authority")
    authority_name = AUTHORITIES[authority].name if authority in AUTHORITIES else str(authority)
    ticket = _value(fields, "ticket_number")
    vdate = date.fromisoformat(str(_value(fields, "violation_date")))
    reason = _value(fields, "violation_reason")
    plate = _value(fields, "vehicle_plate")
    location = _value(fields, "location")
    deadline = check_deadline(vdate, today)

    cited = [rules[g.rule_id], rules["gen-cancel-grounds"], rules["gen-deadline"]]
    citations = [
        {"id": r.id, "title": r.title, "source": r.source, "quote": _first_sentence(r.text)}
        for r in cited
    ]

    vehicle = f"לרכב שמספרו {plate}" if plate else "לרכבי"
    where = f" ב{location}" if location else ""
    lines = [
        "לכבוד",
        f"התובע העירוני, {authority_name}",
        "",
        f"הנדון: בקשה לביטול דוח חניה מספר {ticket}",
        "",
        f'1. ביום {vdate:%d/%m/%Y} נרשם {vehicle} דוח חניה מספר {ticket}{where}, בגין "{reason}".',
        f"2. אני מבקש/ת לבטל את הדוח מהנימוק הבא: {g.label}.",
        f"3. העובדות: {user_facts.strip()}",
    ]
    n = 4
    evidence = str(answers.get("evidence") or "").strip()
    if evidence and evidence != "אין":
        lines.append(f"{n}. מצורפות ראיות: {evidence}")
        n += 1
    main = rules[g.rule_id]
    lines.append(f"{n}. {_first_sentence(main.text)} [מקור: {main.title}]")
    n += 1
    lines.append(
        f"{n}. הבקשה מוגשת בתוך המועד: הדוח מיום {vdate:%d/%m/%Y}, והמועד המחושב להגשה "
        f"הוא {deadline.deadline:%d/%m/%Y}. [מקור: {rules['gen-deadline'].title}]"
    )
    lines += [
        "",
        "לאור האמור, אבקש לבטל את הדוח.",
        "",
        "בכבוד רב,",
        NAME_PLACEHOLDER,
        f"ת.ז. {ID_PLACEHOLDER}",
    ]
    return "\n".join(lines), citations


def unfilled_placeholders(body: str) -> list[str]:
    return [m.group(0) for m in PLACEHOLDER.finditer(body)]
