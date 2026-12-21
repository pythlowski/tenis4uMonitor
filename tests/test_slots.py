from datetime import date, datetime

import pytest

from models.court_availability import CourtAvailability
from slots import CourtSlots, PreviousState, assign_since, ceil_to_slot, merge_intervals, to_slots
from timeutil import TZ

DAY = date(2026, 11, 30)
NEXT = date(2026, 12, 1)
FETCHED = datetime(2026, 11, 30, 12, 5, tzinfo=TZ)
EARLIER = datetime(2026, 11, 29, 9, 0, tzinfo=TZ)


def at(hour, minute=0, day=DAY):
    return datetime(day.year, day.month, day.day, hour, minute)


def free(court_id, start, end, name=None):
    return CourtAvailability(court_id=court_id, court_name=name or f"Badminton {court_id}", start=start, end=end)


def starts(result, court_id="1"):
    [court] = [c for c in result if c.court_id == court_id]
    return [s.strftime("%H:%M") for s in court.starts]


class TestToSlots:
    def test_two_free_hours_give_four_slots(self):
        result = to_slots([free("1", at(16), at(18))], DAY, DAY)
        assert starts(result) == ["16:00", "16:30", "17:00", "17:30"]

    def test_partial_half_hours_are_not_free(self):
        result = to_slots([free("1", at(16, 15), at(17, 50))], DAY, DAY)
        assert starts(result) == ["16:30", "17:00"]

    def test_touching_and_overlapping_intervals_of_one_court_are_merged(self):
        courts = [free("1", at(16, 15), at(16, 45)), free("1", at(16, 45), at(17, 15)), free("1", at(17), at(17, 30))]
        assert starts(to_slots(courts, DAY, DAY)) == ["16:30", "17:00"]

    def test_courts_are_kept_apart(self):
        result = to_slots([free("1", at(16), at(16, 30)), free("2", at(16), at(17), name="Badminton 2")], DAY, DAY)
        assert [(c.court_id, c.court_name, len(c.starts)) for c in result] == [("1", "Badminton 1", 1), ("2", "Badminton 2", 2)]

    def test_slots_outside_the_horizon_are_dropped(self):
        courts = [free("1", at(23, day=date(2026, 11, 29)), at(1, day=DAY)), free("1", at(23, day=NEXT), at(23, 59, day=NEXT))]
        result = to_slots(courts, DAY, DAY)
        assert [s.isoformat() for s in result[0].starts] == ["2026-11-30T00:00:00", "2026-11-30T00:30:00"]

    def test_interval_shorter_than_a_slot_gives_no_court(self):
        assert to_slots([free("1", at(16), at(16, 20))], DAY, DAY) == []

    def test_merge_intervals_handles_unsorted_input(self):
        assert merge_intervals([(at(19), at(20)), (at(17), at(19, 30))]) == [(at(17), at(20))]

    @pytest.mark.parametrize("given, expected", [((16, 0), (16, 0)), ((16, 1), (16, 30)), ((16, 30), (16, 30)), ((16, 31), (17, 0))])
    def test_ceil_to_slot(self, given, expected):
        assert ceil_to_slot(at(*given)) == at(*expected)


def court(*hours, court_id="1", day=DAY):
    return CourtSlots(court_id, f"Badminton {court_id}", tuple(at(h, m, day=day) for h, m in hours))


class TestAssignSince:
    def test_first_fetch_is_a_baseline(self):
        since = assign_since([court((16, 0), (16, 30))], None, FETCHED)
        assert set(since.values()) == {None}

    def test_previously_free_slot_keeps_its_since(self):
        previous = PreviousState({("1", at(16)): EARLIER, ("1", at(16, 30)): None}, DAY, NEXT)
        since = assign_since([court((16, 0), (16, 30))], previous, FETCHED)
        assert since == {("1", at(16)): EARLIER, ("1", at(16, 30)): None}

    def test_newly_freed_slot_gets_the_fetch_time(self):
        previous = PreviousState({("1", at(16)): None}, DAY, NEXT)
        since = assign_since([court((16, 0), (16, 30)), court((16, 0), court_id="2")], previous, FETCHED)
        assert since[("1", at(16, 30))] == FETCHED
        assert since[("2", at(16))] == FETCHED

    def test_slot_booked_and_freed_again_gets_a_new_since(self):
        previous = PreviousState({}, DAY, NEXT)  # the previous fetch saw it booked
        assert assign_since([court((16, 0))], previous, FETCHED) == {("1", at(16)): FETCHED}

    def test_day_entering_the_horizon_is_not_newly_freed(self):
        previous = PreviousState({("1", at(16)): None}, DAY, DAY)
        since = assign_since([court((16, 0)), court((10, 0), day=NEXT)], previous, FETCHED)
        assert since[("1", at(10, day=NEXT))] is None
