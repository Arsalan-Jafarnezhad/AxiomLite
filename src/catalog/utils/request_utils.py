"""Small helpers for safe request metadata handling."""
from __future__ import annotations

import ipaddress

from django.conf import settings
from django.http import HttpRequest


def get_client_ip(request: HttpRequest) -> str | None:
    """Return a validated client IP address.

    ``X-Forwarded-For`` is user-controlled unless the deployment is behind a
    trusted proxy. It is therefore ignored by default. Set
    ``CATALOG_TRUST_X_FORWARDED_FOR=True`` only when your edge proxy replaces
    this header rather than passing arbitrary client values through.
    """
    remote_addr = request.META.get("REMOTE_ADDR")
    trusted_proxy_setting = getattr(settings, "CATALOG_TRUST_X_FORWARDED_FOR", False)
    if isinstance(trusted_proxy_setting, str):
        trusts_forwarded_for = trusted_proxy_setting.strip().lower() in {"1", "true", "yes", "on"}
    else:
        trusts_forwarded_for = bool(trusted_proxy_setting)
    if trusts_forwarded_for:
        forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded_for:
            candidate = forwarded_for.split(",", 1)[0].strip()
            try:
                return str(ipaddress.ip_address(candidate))
            except ValueError:
                pass
    if not remote_addr:
        return None
    try:
        return str(ipaddress.ip_address(remote_addr))
    except ValueError:
        return None


def is_ajax(request: HttpRequest) -> bool:
    """Return whether the request identifies itself as XMLHttpRequest."""
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"
