"""Shared window-rule cases, also run by the frontend (see tests/golden/README.md)."""
import json
from datetime import date, datetime, time
from pathlib import Path

import pytest

from availability import court_windows

GOLDEN = sorted((Path(__file__).parent / "golden").glob("*.json"))


def _at(day: date, hhmm: str) -> datetime:
    return datetime.combine(day, time.fromisoformat(hhmm))


def _since(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _key(window: dict) -> tuple:
    return window["court"], window["start"], window["end"], window["since"]


@pytest.mark.parametrize("path", GOLDEN, ids=[p.stem for p in GOLDEN])
def test_golden_case(path: Path):
    case = json.loads(path.read_text(encoding="utf-8"))
    day = date.fromisoformat(case["date"])
    filters = case["filters"]
    hours = (time.fromisoformat(filters["from"]), time.fromisoformat(filters["to"])) if filters["from"] else None

    actual = []
    for court in case["courts"]:
        slots = [(_at(day, slot["start"]), _since(slot["since"])) for slot in court["slots"]]
        for window in court_windows(slots, filters["duration"], earliest=datetime.fromisoformat(case["now"]), hours=hours):
            actual.append({
                "court": court["short"],
                "start": window.start.strftime("%H:%M"),
                "end": window.end.strftime("%H:%M"),
                "since": window.since.isoformat() if window.since else None,
            })

    assert sorted(map(_key, actual)) == sorted(map(_key, case["expected"])), case["name"]


def test_there_are_golden_cases():
    assert len(GOLDEN) >= 8
