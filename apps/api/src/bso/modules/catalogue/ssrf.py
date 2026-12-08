"""SSRF guard re-exported from bso-domain so both API and worker share one implementation."""

from bso_domain.ssrf import SsrfError, assert_safe_url, pinned_client

__all__ = ["SsrfError", "assert_safe_url", "pinned_client"]
