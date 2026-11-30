import pytest
from pydantic import ValidationError

from services.shared.config import Settings


def test_detector_confidence_can_be_configured_from_environment(monkeypatch):
    monkeypatch.setenv("YOLO_CONFIDENCE", "0.73")
    assert Settings(_env_file=None).YOLO_CONFIDENCE == 0.73


@pytest.mark.parametrize("value", ["-0.1", "1.1", "nan"])
def test_detector_confidence_rejects_invalid_values(monkeypatch, value):
    monkeypatch.setenv("YOLO_CONFIDENCE", value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
