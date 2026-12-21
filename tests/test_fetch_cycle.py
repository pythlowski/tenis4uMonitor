import asyncio
import datetime
import threading

import pytest

from fetch_cycle import FetchCycle, FetchScheduler
from models.court_availability import CourtAvailability
from provider_registry import ProviderRegistry
from slot_cache import CacheRepository, SlotCache
from tests.fakes import TWO_FACILITIES, FakeProvider
from timeutil import TZ

TODAY = datetime.date(2026, 11, 23)
NOW = datetime.datetime(2026, 11, 23, 12, 0, tzinfo=TZ)
COURT = CourtAvailability("c1", "Badminton 1", datetime.datetime(2026, 11, 23, 17), datetime.datetime(2026, 11, 23, 19))


class Recorder:
    name = "recorder"

    def __init__(self, error=None):
        self.calls = []
        self.error = error

    async def run(self, updated):
        self.calls.append(updated)
        if self.error:
            raise self.error


@pytest.fixture
def make_cycle(make_settings, tmp_path):
    def factory(good=None, broken=None, steps=None, clock=lambda: NOW):
        settings = make_settings(TWO_FACILITIES)
        settings.facilities[1].provider = "fake_broken"
        good = good or FakeProvider([COURT])
        broken = broken or FakeProvider(error=RuntimeError("API down"))
        registry = ProviderRegistry(settings, providers={"tenis4u": good, "fake_broken": broken})
        cache, repository = SlotCache(), CacheRepository(tmp_path / "cache")
        cycle = FetchCycle(settings, registry, cache, repository, steps=steps, clock=clock)
        return cycle, cache, repository, good

    return factory


def slot_times(entry, court_id="c1"):
    [court] = [c for c in entry.courts if c.court_id == court_id]
    return [s.start.strftime("%H:%M") for s in court.slots]


class TestFetchCycle:
    def test_fetches_the_full_14_day_horizon(self, make_cycle):
        cycle, _, _, good = make_cycle()
        asyncio.run(cycle.run())
        assert good.calls == [("good", TODAY, datetime.date(2026, 12, 6))]

    def test_failing_facility_does_not_stop_the_others(self, make_cycle):
        recorder = Recorder()
        cycle, cache, repository, _ = make_cycle(steps=[recorder])

        assert asyncio.run(cycle.run()) == ["good"]

        assert slot_times(cache.get("good")) == ["17:00", "17:30", "18:00", "18:30"]
        assert cache.get("broken") is None
        assert recorder.calls == [["good"]]
        assert repository.load("good") == cache.get("good")

    def test_failed_fetch_keeps_the_last_known_data(self, make_cycle):
        good = FakeProvider([COURT])
        cycle, cache, _, _ = make_cycle(good=good)
        asyncio.run(cycle.run())
        before = cache.get("good")

        good.error = RuntimeError("timeout")
        assert asyncio.run(cycle.run()) == []
        assert cache.get("good") == before

    def test_since_tracks_newly_freed_slots_between_cycles(self, make_cycle):
        later = NOW + datetime.timedelta(minutes=5)
        times = iter([NOW, NOW, NOW, later, later, later])
        good = FakeProvider([COURT])
        cycle, cache, _, _ = make_cycle(good=good, clock=lambda: next(times))
        asyncio.run(cycle.run())

        good.courts = [COURT, CourtAvailability("c2", "Badminton 2", COURT.start, COURT.start + datetime.timedelta(minutes=30))]
        asyncio.run(cycle.run())

        entry = cache.get("good")
        since = {(c.court_id, s.start.strftime("%H:%M")): s.since for c in entry.courts for s in c.slots}
        assert since[("c1", "17:00")] is None  # baseline from the first fetch
        assert since[("c2", "17:00")] == later

    def test_timed_out_facility_is_skipped_while_still_running(self, make_cycle):
        release = threading.Event()
        slow = FakeProvider([COURT], block=release)
        cycle, cache, _, _ = make_cycle(good=slow)

        async def two_cycles():
            first = await cycle.run()
            second = await cycle.run()
            release.set()
            await asyncio.sleep(0.05)
            return first, second

        first, second = asyncio.run(two_cycles())
        assert (first, second) == ([], [])
        assert len(slow.calls) == 1  # not started again while the first fetch was hanging
        assert cache.get("good") is None

    def test_failing_step_does_not_stop_the_next_one(self, make_cycle):
        after = Recorder()
        cycle, _, _, _ = make_cycle(steps=[Recorder(error=RuntimeError("boom")), after])
        asyncio.run(cycle.run())
        assert after.calls == [["good"]]

    def test_cached_data_survives_a_restart(self, make_cycle):
        cycle, cache, repository, _ = make_cycle()
        asyncio.run(cycle.run())

        restarted = SlotCache()
        repository.load_into(restarted, ["good", "broken"])
        assert restarted.get("good") == cache.get("good")
        assert restarted.get("broken") is None


class TestSecondsUntilNextSlot:
    """Boundaries for a 20-minute interval are XX:00, XX:20 and XX:40."""

    def seconds(self, minute, second=0, microsecond=0, interval=20):
        fixed = datetime.datetime(2026, 9, 23, 10, minute, second, microsecond)
        return FetchScheduler(cycle=None, interval_minutes=interval, clock=lambda: fixed).seconds_until_next_slot()

    @pytest.mark.parametrize("minute", [0, 20])
    def test_full_interval_when_exactly_on_a_boundary(self, minute):
        assert self.seconds(minute) == 20 * 60

    @pytest.mark.parametrize(
        "minute, second, microsecond, interval, expected",
        [
            (0, 1, 0, 20, 20 * 60 - 1),
            (10, 0, 0, 20, 600),
            (19, 59, 0, 20, 1),
            (0, 0, 500_000, 20, 20 * 60 - 0.5),
            (15, 0, 0, 30, 900),
            (45, 0, 0, 60, 900),
            (2, 0, 0, 5, 180),
        ],
    )
    def test_waits_until_the_next_boundary(self, minute, second, microsecond, interval, expected):
        assert self.seconds(minute, second, microsecond, interval) == pytest.approx(expected, abs=1e-3)


class TestScheduler:
    def test_runs_a_cycle_immediately_at_start(self):
        class Cycle:
            runs = 0

            async def run(self):
                Cycle.runs += 1

        async def start_and_stop():
            scheduler = FetchScheduler(Cycle(), interval_minutes=5)
            scheduler.start()
            await asyncio.sleep(0.05)
            await scheduler.stop()

        asyncio.run(start_and_stop())
        assert Cycle.runs == 1
