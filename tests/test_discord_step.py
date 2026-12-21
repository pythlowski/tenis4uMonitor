import asyncio
import datetime

import pytest

from discord_step import DiscordStep
from fetch_cycle import FetchCycle
from models.court_availability import CourtAvailability
from provider_registry import ProviderRegistry
from slot_cache import CacheRepository, SlotCache
from snapshots_repository import SnapshotRepository
from tests.fakes import TWO_FACILITIES, FakeDispatcher, FakeProvider
from timeutil import TZ

TODAY = datetime.date(2026, 11, 23)
NOW = datetime.datetime(2026, 11, 23, 12, 0, tzinfo=TZ)
COURT = CourtAvailability("c1", "Badminton 1", datetime.datetime(2026, 11, 23, 17), datetime.datetime(2026, 11, 23, 19))


@pytest.fixture
def make_pipeline(make_settings, tmp_path):
    """A fetch cycle with the Discord step, as the service runs it, with fake providers and dispatcher."""

    def factory(good=None, broken=None):
        settings = make_settings(TWO_FACILITIES)
        settings.facilities[1].provider = "fake_broken"
        good = good or FakeProvider([COURT])
        broken = broken or FakeProvider(error=RuntimeError("API down"))
        registry = ProviderRegistry(settings, providers={"tenis4u": good, "fake_broken": broken})
        cache = SlotCache()
        dispatcher = FakeDispatcher()
        step = DiscordStep(
            settings, registry, cache, SnapshotRepository(tmp_path / "snapshots"),
            dispatcher=dispatcher, today=lambda: TODAY, clock=lambda: NOW,
        )
        cycle = FetchCycle(settings, registry, cache, CacheRepository(tmp_path / "cache"), steps=[step], clock=lambda: NOW)

        def run_cycle():
            asyncio.run(cycle.run())
            return dispatcher.dispatched[-1] if dispatcher.dispatched else []

        return run_cycle, dispatcher, settings, good

    return factory


class TestDiscordStep:
    def test_failing_facility_does_not_stop_others_and_keeps_its_snapshot(self, make_pipeline, tmp_path):
        run_cycle, dispatcher, _, _ = make_pipeline()
        (tmp_path / "snapshots").mkdir()
        (tmp_path / "snapshots" / "broken.json").write_text("previous", encoding="utf-8")

        results = run_cycle()

        assert [r.facility.key for r in results] == ["good"]
        assert (tmp_path / "snapshots" / "broken.json").read_text(encoding="utf-8") == "previous"
        assert (tmp_path / "snapshots" / "good.json").exists()

    def test_windows_follow_the_configured_hours_and_length(self, make_pipeline):
        run_cycle, _, _, _ = make_pipeline()
        [result] = run_cycle()
        # free 17:00-19:00 inside the default 16:30-22:30, 60 min, starting every 30 min
        assert [(w.start.strftime("%H:%M"), w.end.strftime("%H:%M")) for w in result.windows] == [
            ("17:00", "18:00"), ("17:30", "18:30"), ("18:00", "19:00"),
        ]

    def test_only_days_within_days_ahead_are_reported(self, make_pipeline):
        later = CourtAvailability("c1", "Badminton 1", datetime.datetime(2026, 11, 26, 17), datetime.datetime(2026, 11, 26, 18))
        run_cycle, _, _, _ = make_pipeline(good=FakeProvider([COURT, later]))
        [result] = run_cycle()
        assert {w.start.date() for w in result.windows} == {TODAY}  # days_ahead = 3: 23-25 Nov

    def test_first_run_is_baseline_then_unchanged(self, make_pipeline):
        run_cycle, _, _, _ = make_pipeline()
        [first] = run_cycle()
        [second] = run_cycle()
        assert first.is_baseline and first.changed and first.new_windows == []
        assert not second.is_baseline and not second.changed

    def test_new_window_after_baseline(self, make_pipeline):
        good = FakeProvider([COURT])
        run_cycle, _, _, _ = make_pipeline(good=good)
        run_cycle()

        good.courts = [COURT, CourtAvailability("c2", "Badminton 2", COURT.start, COURT.end)]
        [result] = run_cycle()

        assert {w.court_id for w in result.new_windows} == {"c2"}
        assert len(result.new_windows) == 3  # 17-18, 17:30-18:30, 18-19
        assert result.changed

    def test_booking_url_from_provider_or_override(self, make_pipeline):
        run_cycle, _, settings, _ = make_pipeline()
        [result] = run_cycle()
        assert result.booking_url == "https://book"

        settings.facilities[0].booking_url = "https://override"
        [result] = run_cycle()
        assert result.booking_url == "https://override"

    def test_nothing_dispatched_when_every_facility_fails(self, make_pipeline):
        run_cycle, dispatcher, _, _ = make_pipeline(good=FakeProvider(error=RuntimeError("x")))
        assert run_cycle() == []
        assert dispatcher.dispatched == []
