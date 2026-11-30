"""Fail CI when an integration test is missing, skipped, or has failed."""

import argparse
from pathlib import Path
from xml.etree import ElementTree


def verify_report(path: Path, minimum_tests: int) -> int:
    """Return executed tests or raise on missing, skipped, or failed cases."""
    root = ElementTree.parse(path).getroot()
    cases = root.findall(".//testcase")
    if len(cases) < minimum_tests:
        raise ValueError(f"Expected at least {minimum_tests} tests; collected {len(cases)}")
    problems = [
        f"{case.attrib.get('classname', '')}::{case.attrib.get('name', '')}: {reason.tag}"
        for case in cases
        for reason in case
        if reason.tag in {"skipped", "failure", "error"}
    ]
    if problems:
        raise ValueError("Integration suite is not fully executed:\n" + "\n".join(problems))
    return len(cases)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--minimum-tests", type=int, required=True)
    args = parser.parse_args()
    if args.minimum_tests < 1:
        parser.error("--minimum-tests must be positive")
    print(f"Verified {verify_report(args.report, args.minimum_tests)} executed integration tests")


if __name__ == "__main__":
    main()
