from __future__ import annotations

from http_client import HttpClient
from providers import create_provider, provider_class
from providers.base import SlotProvider
from proxy_background_service import ProxyBackgroundService
from settings import FacilityConfig, Settings


class ProviderRegistry:
    """One provider instance per provider name; the proxy pool only for providers that need it."""

    def __init__(
        self,
        settings: Settings,
        http: HttpClient | None = None,
        providers: dict[str, SlotProvider] | None = None,
    ):
        self.settings = settings
        self._http = http  # when given, used for every provider (tests)
        self._proxied_http: HttpClient | None = None
        self._direct_http: HttpClient | None = None
        self.providers: dict[str, SlotProvider] = dict(providers or {})

    def get(self, name: str) -> SlotProvider:
        if name not in self.providers:
            self.providers[name] = create_provider(name, self._http_for(provider_class(name).USES_PROXY))
        return self.providers[name]

    def prepare(self) -> None:
        """Create the configured providers up front, so the proxy pool starts collecting at app start."""
        for name in dict.fromkeys(facility.provider for facility in self.settings.facilities):
            self.get(name)

    def booking_url(self, facility: FacilityConfig) -> str:
        return facility.booking_url or self.get(facility.provider).booking_url(facility)

    def _http_for(self, uses_proxy: bool) -> HttpClient:
        if self._http is not None:
            return self._http
        if not uses_proxy:
            self._direct_http = self._direct_http or HttpClient()
            return self._direct_http
        if self._proxied_http is None:
            self._proxied_http = HttpClient(ProxyBackgroundService(max_proxies_ready=self.settings.max_proxies_ready))
        return self._proxied_http
