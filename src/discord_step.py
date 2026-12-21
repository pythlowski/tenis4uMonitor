"""Post-cycle step: Discord reports, as before the web app, now computed from the cached slots (BR-6)."""
from __future__ import annotations

import asyncio
import datetime
from collections.abc import Callable

from availability import discord_windows
from logger import Logger
from models.facility_result import FacilityResult
from models.facility_snapshot import FacilitySnapshot
from notifications.discord_notifier import DiscordNotifier
from notifications.message_formatter import MessageFormatter
from notifications.notification_dispatcher import NotificationDispatcher
from provider_registry import ProviderRegistry
from settings import Settings
from slot_cache import SlotCache
from snapshots_comparator import SnapshotsComparator
from snapshots_repository import SnapshotRepository
import timeutil


class DiscordStep:
    name = "discord"

    def __init__(
        self,
        settings: Settings,
        registry: ProviderRegistry,
        cache: SlotCache,
        repository: SnapshotRepository,
        dispatcher: NotificationDispatcher | None = None,
        comparator: SnapshotsComparator | None = None,
        today: Callable[[], datetime.date] = timeutil.today,
        clock: Callable[[], datetime.datetime] = timeutil.now,
    ):
        self.logger = Logger("DISCORD_STEP")
        self.settings = settings
        self.registry = registry
        self.cache = cache
        self.repository = repository
        self.comparator = comparator or SnapshotsComparator()
        self.dispatcher = dispatcher or NotificationDispatcher(
            settings.discord, DiscordNotifier(), MessageFormatter(settings.weekdays)
        )
        self._today = today
        self._clock = clock

    async def run(self, updated: list[str]) -> None:
        await asyncio.to_thread(self.run_sync, updated)

    def run_sync(self, updated: list[str]) -> list[FacilityResult]:
        date_from = self._today()
        date_to = date_from + datetime.timedelta(days=self.settings.days_ahead - 1)

        results = []
        for facility in self.settings.facilities:
            entry = self.cache.get(facility.key)
            if facility.key not in updated or entry is None:
                continue  # failed this cycle: its previous snapshot stays untouched
            try:
                windows = discord_windows(entry.court_slots(), self.settings.discord_filters, date_from, date_to)
                new = FacilitySnapshot(facility_key=facility.key, taken_at=self._clock(), windows=windows)
                diff = self.comparator.get_diff(old=self.repository.get(facility.key), new=new)
                self.repository.save(new)
                results.append(FacilityResult(
                    facility=facility,
                    booking_url=self.registry.booking_url(facility),
                    windows=windows,
                    new_windows=diff.new_windows,
                    changed=diff.changed,
                    is_baseline=diff.is_baseline,
                ))
            except Exception as err:
                self.logger.exception(f"[{facility.key}] Discord report failed: {err}")

        if results:
            self.dispatcher.dispatch(results)
        return results
