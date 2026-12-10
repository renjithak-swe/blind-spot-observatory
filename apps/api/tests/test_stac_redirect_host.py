"""A provider redirect may stay on the configured endpoint host; it may never leave it."""
from types import SimpleNamespace

import pytest
from bso.modules.catalogue.stac_adapter import ProviderError, _EndpointHostIO


def _resp(location: str) -> SimpleNamespace:
    return SimpleNamespace(is_redirect=True, url="https://stac.example.org/search", headers={"location": location})


def test_redirect_on_the_same_host_is_allowed_and_off_host_is_refused() -> None:
    io = _EndpointHostIO("stac.example.org")
    r = _resp("/search?page=2")
    assert io._check_redirect(r) is r
    for bad in ("https://169.254.169.254/latest", "https://evil.example.net/x", "http://stac.example.org/search"):
        with pytest.raises(ProviderError):
            io._check_redirect(_resp(bad))
