"""Opt-in live Bedrock checks; run explicitly with pytest manual_checks/test_appeals_bedrock.py."""

import os
from pathlib import Path

import pytest

from services.appeals_service.services import extraction


@pytest.mark.parametrize(
    ("filename", "content_type"),
    [("parking_ticket.png", "image/png"), ("parking_ticket.pdf", "application/pdf")],
)
async def test_live_bedrock_extraction(filename: str, content_type: str) -> None:
    root = Path(os.environ.get("APPEALS_FIXTURE_DIR", "tmp/ocr-test"))
    ticket = root / filename
    assert ticket.is_file(), "Local ticket fixture missing"
    raw = await extraction.BedrockExtractor().extract(content_type, ticket.read_bytes())
    fields = extraction.build_fields(raw)
    assert set(fields) == set(extraction.FIELDS)
    assert sum(field["value"] is not None for field in fields.values()) >= 4
    assert all(field["source"] == "extracted" for field in fields.values())
    assert all(field["uncertain"] for field in fields.values() if field["value"] is None)
