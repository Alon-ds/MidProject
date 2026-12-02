"""Fail closed until real chronological validation is available."""


def release_gate(report: dict) -> bool:
    return (
        report.get("synthetic_only") is False
        and report.get("chronological_holdout") is True
        and report.get("independent_review") is True
        and report.get("baseline_improvement", 0) >= 0.15
        and report.get("calibration_verified") is True
    )


def local_response(report: dict) -> dict:
    if not release_gate(report):
        return {
            "status": "experimental",
            "availability_probability": None,
            "occupancy_percent": None,
        }
    return {
        "status": "eligible_for_review",
        "availability_probability": None,
        "occupancy_percent": None,
    }
