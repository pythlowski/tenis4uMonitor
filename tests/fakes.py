"""Test doubles shared across test modules."""
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class FakeHttp:
    """Records GET calls and answers from a list of responders.

    `routes` maps a URL prefix to either a string body or a callable(url, params) -> str.
    """

    def __init__(self, routes: dict | None = None):
        self.routes = routes or {}
        self.calls: list[dict] = []

    def get(self, url, headers=None, params=None):
        self.calls.append({"url": url, "headers": headers, "params": params})
        for prefix, responder in self.routes.items():
            if url.startswith(prefix):
                if isinstance(responder, Exception):
                    raise responder
                return responder(url, params) if callable(responder) else responder
        raise AssertionError(f"Unexpected GET {url}")


class FakeProvider:
    """A SlotProvider stand-in: returns `courts`, or raises `error`; records every fetch."""

    def __init__(self, courts=None, error=None, booking="https://book", block=None):
        self.courts = courts or []
        self.error = error
        self.booking = booking
        self.block = block  # a threading.Event to wait on before answering (slow provider)
        self.calls = []

    def fetch_availability(self, facility, date_from, date_to):
        self.calls.append((facility.key, date_from, date_to))
        if self.block is not None:
            self.block.wait(5)
        if self.error:
            raise self.error
        return self.courts

    def booking_url(self, facility):
        return self.booking


class FakeDispatcher:
    def __init__(self):
        self.dispatched = []

    def dispatch(self, results):
        self.dispatched.append(results)


TWO_FACILITIES = """
days_ahead = 3
facility_timeout_seconds = 0.2

[discord]
mode = "global"

[[facilities]]
key = "good"
name = "Good"
provider = "tenis4u"
facility_id = "1"
court_type = "badminton"

[[facilities]]
key = "broken"
name = "Broken"
provider = "tenis4u"  # re-routed to its own fake in the tests
facility_id = "2"
court_type = "badminton"
"""
