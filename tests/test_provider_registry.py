import pytest

from providers import PROVIDERS, create_provider
from providers.tenis4u import Tenis4uProvider
from tests.fakes import FakeHttp


def test_known_provider_resolves():
    http = FakeHttp()
    provider = create_provider("tenis4u", http)
    assert isinstance(provider, Tenis4uProvider)
    assert provider.http is http


def test_unknown_provider_raises():
    with pytest.raises(ValueError, match="Unknown provider"):
        create_provider("nope", FakeHttp())


def test_registry_keys_match_provider_names():
    assert all(cls.name == name for name, cls in PROVIDERS.items())


def test_twojtenis_is_registered():
    from providers.twojtenis import TwojTenisProvider

    assert isinstance(create_provider("twojtenis", FakeHttp()), TwojTenisProvider)


class TestProviderPool:
    def test_only_tenis4u_goes_through_the_proxy_pool(self, make_settings):
        from unittest.mock import patch

        from provider_registry import ProviderRegistry

        with patch("provider_registry.ProxyBackgroundService") as proxy_service:
            registry = ProviderRegistry(make_settings())
            assert registry.get("twojtenis").http.proxy_service is None
            proxy_service.assert_not_called()  # the pool is not even started without a proxied provider

            assert registry.get("tenis4u").http.proxy_service is proxy_service.return_value
            proxy_service.assert_called_once()

    def test_prepare_starts_the_proxy_pool_before_any_cycle(self, make_settings):
        from unittest.mock import patch

        from provider_registry import ProviderRegistry

        with patch("provider_registry.ProxyBackgroundService") as proxy_service:
            registry = ProviderRegistry(make_settings())
            registry.prepare()
            proxy_service.assert_called_once()
            assert set(registry.providers) == {"tenis4u"}
