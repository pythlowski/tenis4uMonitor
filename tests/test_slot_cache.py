import datetime

from slot_cache import CacheEntry, CacheRepository, SlotCache
from slots import CourtSlots
from timeutil import TZ

FETCHED = datetime.datetime(2026, 11, 30, 12, 5, tzinfo=TZ)
START = datetime.datetime(2026, 11, 30, 17, 0)


def entry(key="good"):
    courts = [CourtSlots("c1", "Badminton 1", (START,))]
    return CacheEntry.build(key, courts, {("c1", START): FETCHED}, FETCHED, START.date(), START.date())


class TestCacheRepository:
    def test_saved_entry_loads_back_unchanged(self, tmp_path):
        repository = CacheRepository(tmp_path)
        repository.save(entry())
        assert repository.load("good") == entry()
        assert not list(tmp_path.glob("*.tmp"))  # written atomically, no leftovers

    def test_unreadable_file_is_ignored(self, tmp_path):
        (tmp_path / "good.json").write_text("{not json", encoding="utf-8")
        assert CacheRepository(tmp_path).load("good") is None

    def test_missing_file_gives_nothing(self, tmp_path):
        assert CacheRepository(tmp_path).load("good") is None

    def test_load_into_fills_the_cache_for_known_facilities_only(self, tmp_path):
        repository = CacheRepository(tmp_path)
        repository.save(entry("good"))
        repository.save(entry("removed_from_config"))
        cache = SlotCache()
        repository.load_into(cache, ["good", "broken"])
        assert cache.get("good") == entry("good")
        assert cache.get("removed_from_config") is None


def test_entry_round_trips_slots_and_since():
    restored = entry().previous_state()
    assert restored.since == {("c1", START): FETCHED}
    assert entry().court_slots() == [CourtSlots("c1", "Badminton 1", (START,))]
