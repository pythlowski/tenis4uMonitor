from datetime import date, datetime, time

import pytest

from availability import AvailabilityFilters, court_windows, discord_windows, slot_count
from models.free_window import FreeWindow
from slots import CourtSlots
from timeutil import TZ

MONDAY = date(2026, 11, 23)
TUESDAY = date(2026, 11, 24)


def at(day, hour, minute=0):
    return datetime(day.year, day.month, day.day, hour, minute)


def run(day, first, last, court_id="1"):
    """Slots from `first` up to and including `last` (hour, minute) on one court."""
    start, end = at(day, *first), at(day, *last)
    slots = []
    while start <= end:
        slots.append(start)
        start = start.replace(minute=30) if start.minute == 0 else start.replace(hour=start.hour + 1, minute=0)
    return CourtSlots(court_id, f"Court {court_id}", tuple(slots))


def discord(courts, **filters):
    defaults = dict(begin_time=time(16, 30), end_time=time(22, 30), duration_minutes=60)
    return discord_windows(courts, AvailabilityFilters(**{**defaults, **filters}), MONDAY, TUESDAY)


class TestDiscordWindows:
    def test_two_free_hours_give_three_one_hour_windows(self):
        windows = discord([run(MONDAY, (17, 0), (18, 30))])
        assert [(w.start.time(), w.end.time()) for w in windows] == [(time(17), time(18)), (time(17, 30), time(18, 30)), (time(18), time(19))]

    def test_clipped_to_begin_and_end_time(self):
        windows = discord([run(MONDAY, (10, 0), (23, 0))])
        assert (windows[0].start, windows[-1].end) == (at(MONDAY, 16, 30), at(MONDAY, 22, 30))

    def test_weekdays_filter(self):
        windows = discord([run(MONDAY, (17, 0), (18, 30)), run(TUESDAY, (17, 0), (18, 30), court_id="2")], weekdays=("Tuesday",))
        assert {w.start.date() for w in windows} == {TUESDAY}

    def test_days_outside_the_look_ahead_are_ignored(self):
        later = date(2026, 11, 25)
        assert discord([run(later, (17, 0), (18, 30))]) == []

    def test_different_courts_are_never_combined(self):
        windows = discord([run(MONDAY, (17, 0), (17, 30), "1"), run(MONDAY, (18, 0), (18, 30), "2")])
        assert windows == [
            FreeWindow(at(MONDAY, 17), at(MONDAY, 18), "1", "Court 1"),
            FreeWindow(at(MONDAY, 18), at(MONDAY, 19), "2", "Court 2"),
        ]

    def test_result_is_sorted_and_carries_the_court_name(self):
        windows = discord([run(TUESDAY, (17, 0), (17, 30), "b"), run(MONDAY, (17, 0), (17, 30), "b"), run(MONDAY, (17, 0), (17, 30), "a")])
        assert [(w.start.day, w.court_id, w.court_name) for w in windows] == [(23, "a", "Court a"), (23, "b", "Court b"), (24, "b", "Court b")]


class TestCourtWindows:
    def test_window_since_is_the_latest_known_since(self):
        older, newer = datetime(2026, 11, 22, 9, tzinfo=TZ), datetime(2026, 11, 23, 9, tzinfo=TZ)
        slots = [(at(MONDAY, 17), older), (at(MONDAY, 17, 30), None), (at(MONDAY, 18), newer)]
        windows = court_windows(slots, 60)
        assert [w.since for w in windows] == [older, newer]

    def test_unknown_since_everywhere_gives_none(self):
        [window] = court_windows([(at(MONDAY, 17), None), (at(MONDAY, 17, 30), None)], 60)
        assert window.since is None

    def test_windows_starting_before_earliest_are_dropped(self):
        slots = [(at(MONDAY, h, m), None) for h, m in [(17, 0), (17, 30), (18, 0)]]
        assert [w.start for w in court_windows(slots, 60, earliest=at(MONDAY, 17, 10))] == [at(MONDAY, 17, 30)]

    @pytest.mark.parametrize("minutes", [0, 45, -30])
    def test_duration_must_be_whole_slots(self, minutes):
        with pytest.raises(ValueError):
            slot_count(minutes)
