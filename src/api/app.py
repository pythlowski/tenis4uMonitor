"""The single service: API + 5-min fetch cycle + Discord step (ADR-0001, ADR-0002).

Run with one worker only: the cycle and the cache live in this process.
    uvicorn api.app:create_app --factory --app-dir src --workers 1
"""
from __future__ import annotations

import datetime
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from api.routes import Services, router
from discord_step import DiscordStep
from fetch_cycle import FetchCycle, FetchScheduler
from logger import Logger
from provider_registry import ProviderRegistry
from settings import Settings
from slot_cache import CacheRepository, SlotCache
from snapshots_repository import SnapshotRepository
import timeutil

API_TITLE = "Free Court Finder API"


def build_app(lifespan=None) -> FastAPI:
    """The FastAPI app with its routes, without services (used for the OpenAPI export)."""
    app = FastAPI(title=API_TITLE, version="1", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.include_router(router)
    return app


def create_app(
    settings: Settings | None = None,
    registry: ProviderRegistry | None = None,
    run_scheduler: bool = True,
    clock: Callable[[], datetime.datetime] = timeutil.now,
) -> FastAPI:
    logger = Logger("APP")
    settings = settings or Settings()
    state_dir = Path(settings.state_dir)
    registry = registry or ProviderRegistry(settings)
    cache = SlotCache()
    cache_repository = CacheRepository(state_dir / "cache")

    steps = []
    if settings.discord.mode != "off":
        steps.append(DiscordStep(
            settings, registry, cache, SnapshotRepository(state_dir / "snapshots"),
            today=lambda: clock().date(), clock=clock,
        ))
    cycle = FetchCycle(settings, registry, cache, cache_repository, steps=steps, clock=clock)
    scheduler = FetchScheduler(cycle, settings.fetch_interval_minutes)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        cache_repository.load_into(cache, [facility.key for facility in settings.facilities])
        if run_scheduler:
            registry.prepare()
            scheduler.start()
            logger.info(f"Fetch cycle every {settings.fetch_interval_minutes} min; Discord mode: {settings.discord.mode}.")
        yield
        await scheduler.stop()

    app = build_app(lifespan)
    app.state.services = Services(settings=settings, registry=registry, cache=cache, cycle=cycle, today=lambda: clock().date())
    return app
