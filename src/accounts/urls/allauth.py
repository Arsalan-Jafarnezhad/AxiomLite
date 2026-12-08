"""Allauth URL configuration using AxiomLite's public auth slugs."""

import re
from collections.abc import Iterable

from allauth import app_settings as allauth_app_settings
from allauth.account import urls as allauth_account_urls
from allauth.socialaccount import views as socialaccount_views
from allauth.urls import build_provider_urlpatterns
from django.urls import URLPattern, URLResolver, include, path
from django.urls.resolvers import RegexPattern, RoutePattern
from django.views.generic.base import RedirectView

from accounts.views.authentication import SignInView, SignOutView, SignUpView

LEGACY_ACCOUNT_ROUTE_NAMES = {
    "account_login",
    "account_logout",
    "account_signup",
}
LEGACY_AUTH_PATH_SEGMENTS = {"signin", "signout", "signup"}


def _route_string(pattern: URLPattern | URLResolver) -> str:
    """Return the textual route for a Django URL pattern."""
    route = pattern.pattern

    if isinstance(route, RoutePattern):
        return str(route)

    if isinstance(route, RegexPattern):
        return route.regex.pattern

    return ""


def _has_legacy_auth_segment(route: str) -> bool:
    """Check whether a route contains an obsolete auth path segment."""
    segments = re.split(r"[/^$]+", route)
    return any(
        segment.lower() in LEGACY_AUTH_PATH_SEGMENTS
        for segment in segments
        if segment
    )


def _rewrite_login_segment(
    pattern: RoutePattern | RegexPattern,
    *,
    is_endpoint: bool,
) -> RoutePattern | RegexPattern:
    """Replace standalone `login` URL segments with `sign-in`."""
    if isinstance(pattern, RoutePattern):
        route = re.sub(
            r"(^|/)login(?=/|$)",
            r"\1sign-in",
            str(pattern),
            flags=re.IGNORECASE,
        )
        return RoutePattern(
            route,
            name=pattern.name,
            is_endpoint=is_endpoint,
        )

    regex = re.sub(
        r"(^|/)login(?=/|$)",
        r"\1sign-in",
        pattern.regex.pattern,
        flags=re.IGNORECASE,
    )
    return RegexPattern(
        regex,
        name=pattern.name,
        is_endpoint=is_endpoint,
    )


def _rewrite_url_pattern(
    pattern: URLPattern | URLResolver,
) -> URLPattern | URLResolver:
    """Clone a URL pattern while rewriting its login path segments."""
    is_endpoint = isinstance(pattern, URLPattern)
    original_pattern = pattern.pattern

    if isinstance(original_pattern, (RoutePattern, RegexPattern)):
        rewritten_pattern = _rewrite_login_segment(
            original_pattern,
            is_endpoint=is_endpoint,
        )
    else:
        rewritten_pattern = original_pattern

    if is_endpoint:
        return URLPattern(
            rewritten_pattern,
            pattern.callback,
            pattern.default_args,
            pattern.name,
        )

    return URLResolver(
        rewritten_pattern,
        [
            _rewrite_url_pattern(child)
            for child in pattern.url_patterns
        ],
        default_kwargs=pattern.default_kwargs,
        app_name=pattern.app_name,
        namespace=pattern.namespace,
    )


def _get_account_urlpatterns() -> list[URLPattern | URLResolver]:
    """Keep non-entry allauth account routes, rewriting login subpaths."""
    patterns: list[URLPattern | URLResolver] = []

    for pattern in allauth_account_urls.urlpatterns:
        route = _route_string(pattern)
        route_name = getattr(pattern, "name", None)

        if route_name in LEGACY_ACCOUNT_ROUTE_NAMES:
            continue

        if _has_legacy_auth_segment(route):
            continue

        patterns.append(_rewrite_url_pattern(pattern))

    return patterns


def _rewrite_provider_urlpatterns(
    patterns: Iterable[URLPattern | URLResolver],
) -> list[URLPattern | URLResolver]:
    """Move provider login and callback endpoints to `sign-in` paths."""
    return [_rewrite_url_pattern(pattern) for pattern in patterns]


urlpatterns: list[URLPattern | URLResolver] = [
    # Keep old allauth account entry points working as redirects.
    path(
        "login/",
        RedirectView.as_view(
            pattern_name="account_login",
            query_string=True,
        ),
        name="legacy-allauth-login",
    ),
    path(
        "logout/",
        RedirectView.as_view(
            pattern_name="account_logout",
            query_string=True,
        ),
        name="legacy-allauth-logout",
    ),
    # Canonical account endpoints. These names are used internally by allauth.
    path("sign-in/", SignInView.as_view(), name="account_login"),
    path("sign-up/", SignUpView.as_view(), name="account_signup"),
    path("sign-out/", SignOutView.as_view(), name="account_logout"),
]

urlpatterns.extend(_get_account_urlpatterns())

if allauth_app_settings.MFA_ENABLED:
    urlpatterns.append(path("2fa/", include("allauth.mfa.urls")))

if allauth_app_settings.SOCIALACCOUNT_ENABLED:
    # These are the non-provider social-account views normally mounted below
    # /3rdparty/. Their names remain unchanged for allauth's reverse() calls.
    urlpatterns.extend(
        [
            path(
                "sign-in/cancelled/",
                socialaccount_views.login_cancelled,
                name="socialaccount_login_cancelled",
            ),
            path(
                "sign-in/error/",
                socialaccount_views.login_error,
                name="socialaccount_login_error",
            ),
            path(
                "sign-up/social/",
                socialaccount_views.signup,
                name="socialaccount_signup",
            ),
            path(
                "sign-in/connections/",
                socialaccount_views.connections,
                name="socialaccount_connections",
            ),
        ]
    )
    urlpatterns.extend(
        _rewrite_provider_urlpatterns(build_provider_urlpatterns())
    )

if allauth_app_settings.USERSESSIONS_ENABLED:
    urlpatterns.append(path("sessions/", include("allauth.usersessions.urls")))
