"""Autofill package for the user's own browser (FR-17, human in the loop).

The service never submits anything. It hands the user a package that ``scripts/appeal_autofill.py``
opens locally in a visible browser: it fills the fields it can find by their labels, shows a
side panel with every value to copy, and never presses "send". The user reads the filled form,
ticks any declarations and presses "send" themselves."""

from dataclasses import dataclass
from typing import Any

from services.shared.config import settings

DEMO = "demo"
AUTHORITY = "authority"


@dataclass(frozen=True)
class SiteProfile:
    authority: str
    start_url: str
    verified_fields: bool  # True only when the field labels were checked against the live form
    note: str


# The live Tel Aviv page lists the cancellation forms. Its form fields have not been mapped, so the
# script fills what it can by label and the side panel covers the rest.
PROFILES: dict[str, SiteProfile] = {
    "tel_aviv": SiteProfile(
        authority="tel_aviv",
        start_url="https://www.tel-aviv.gov.il/About/Pages/CancelReports.aspx",
        verified_fields=False,
        note=(
            "זה אתר העירייה האמיתי. בחר בו את הטופס המתאים. המערכת תנסה למלא שדות לפי הכותרות "
            "שלהם, ומה שלא ימולא מופיע בחלונית הצד להעתקה. אתה לוחץ על שליחה בעצמך."
        ),
    ),
}

# Label text the script looks for, per value. First match wins.
LABELS: dict[str, list[str]] = {
    "ticket_number": ["מספר דוח", "מס' דוח", "מספר הדוח", "מס דוח"],
    "vehicle_plate": ["מספר רכב", "מס' רכב", "מספר הרכב", "מס רכב"],
    "id_number": ["תעודת זהות", "מספר זהות", "ת.ז", 'ת"ז'],
    "full_name": ["שם מלא", "שם המבקש", "שם"],
    "violation_date": ["תאריך הדוח", "תאריך העבירה"],
    "letter": ["נימוקי הבקשה", "נימוק", "פירוט הבקשה", "תוכן הבקשה", "הסבר"],
}

FIELD_TITLES = {
    "ticket_number": "מספר דוח",
    "vehicle_plate": "מספר רכב",
    "id_number": "תעודת זהות",
    "full_name": "שם מלא",
    "violation_date": "תאריך הדוח",
    "letter": "נוסח הבקשה",
}


def demo_form_url() -> str:
    return settings.APPEALS_DEMO_FORM_URL


def build_package(
    *,
    appeal_id: str,
    target: str,
    authority: str | None,
    fields: dict[str, Any],
    letter: str,
    text_hash: str,
    full_name: str | None,
    id_number: str | None,
) -> dict[str, Any]:
    profile = PROFILES.get(authority or "") if target == AUTHORITY else None
    if target == AUTHORITY and profile is None:
        raise ValueError("no site profile for this authority")
    start_url = profile.start_url if profile else demo_form_url()

    def value(name: str) -> str | None:
        v = (fields.get(name) or {}).get("value")
        return str(v) if v not in (None, "") else None

    raw = {
        "ticket_number": value("ticket_number"),
        "vehicle_plate": value("vehicle_plate"),
        "violation_date": value("violation_date"),
        "full_name": (full_name or "").strip() or None,
        "id_number": (id_number or "").strip() or None,
        "letter": letter,
    }
    return {
        "version": 1,
        "appeal_id": appeal_id,
        "target": target,
        "is_demo": profile is None,
        "start_url": start_url,
        "verified_fields": bool(profile and profile.verified_fields),
        "note": profile.note
        if profile
        else "טופס הדגמה של Just4Park. שום דבר לא נשלח לרשות. בסוף יוצג מספר אסמכתא לדוגמה.",
        "text_hash": text_hash,
        "fields": [
            {"key": k, "title": FIELD_TITLES[k], "labels": LABELS[k], "value": v}
            for k, v in raw.items()
            if v is not None
        ],
        "never_submit": True,
    }
