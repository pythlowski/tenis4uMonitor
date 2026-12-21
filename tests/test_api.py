import asyncio
import datetime

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from models.court_availability import CourtAvailability
from provider_registry import ProviderRegistry
from tests.fakes import TWO_FACILITIES, FakeProvider
from timeutil import TZ

TODAY = datetime.date(2026, 11, 23)
NOW = datetime.datetime(2026, 11, 23, 8, 0, tzinfo=TZ)


def free(court_id, name, day, start, end):
    return CourtAvailability(court_id, name, datetime.datetime.combine(day, start), datetime.datetime.combine(day, end))


COURTS = [
    free("c10", "Badminton 10", TODAY, datetime.time(17), datetime.time(18)),
    free("c2", "Badminton 2", TODAY, datetime.time(9), datetime.time(9, 30)),
    free("c2", "Badminton 2", TODAY + datetime.timedelta(days=2), datetime.time(20), datetime.time(21)),
]


@pytest.fixture
def client(make_settings):
    """The app with fake providers, one completed fetch cycle and no background scheduler."""
    settings = make_settings(TWO_FACILITIES.replace('mode = "global"', 'mode = "off"'), env={})
    settings.facilities[1].provider = "fake_broken"
    registry = ProviderRegistry(settings, providers={
        "tenis4u": FakeProvider(COURTS, booking="https://book/1"),
        "fake_broken": FakeProvider(error=RuntimeError("down"), booking="https://book/2"),
    })
    app = create_app(settings, registry, run_scheduler=False, clock=lambda: NOW)
    with TestClient(app) as test_client:
        asyncio.run(app.state.services.cycle.run())
        yield test_client


def test_availability_shape(client):
    response = client.get("/api/v1/availability")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"

    body = response.json()
    assert body["timezone"] == "Europe/Warsaw" and body["slot_minutes"] == 30
    good, broken = body["facilities"]
    assert (good["id"], good["name"], good["booking_url"]) == ("tenis4u:1", "Good", "https://book/1")
    assert good["fetched_at"] is not None
    assert len(good["days"]) == 14 and good["days"][0]["date"] == "2026-11-23"


def test_courts_in_natural_order_with_short_names_and_slots(client):
    [today, _, in_two_days, *_] = client.get("/api/v1/availability").json()["facilities"][0]["days"]
    assert [(c["name"], c["short"]) for c in today["courts"]] == [("Badminton 2", "b2"), ("Badminton 10", "b10")]
    assert today["courts"][1]["slots"] == [{"start": "17:00", "since": None}, {"start": "17:30", "since": None}]
    assert [s["start"] for s in in_two_days["courts"][0]["slots"]] == ["20:00", "20:30"]


def test_day_without_free_slots_has_no_courts(client):
    days = client.get("/api/v1/availability").json()["facilities"][0]["days"]
    assert days[1]["courts"] == []


def test_never_fetched_facility_has_no_data_and_no_error_details(client):
    broken = client.get("/api/v1/availability").json()["facilities"][1]
    assert broken["fetched_at"] is None
    assert all(day["courts"] == [] for day in broken["days"]) and len(broken["days"]) == 14
    assert set(broken) == {"id", "name", "booking_url", "fetched_at", "days"}


def test_health(client):
    response = client.get("/api/health")
    assert response.json()["status"] == "ok"
    assert response.json()["last_cycle_finished_at"] is not None


def test_openapi_schema_is_served(client):
    assert "/api/v1/availability" in client.get("/api/openapi.json").json()["paths"]
