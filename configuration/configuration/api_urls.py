"""Root URL configuration for the versioned REST API.

This module wires every versioned API surface under ``/api/<version>/`` and
exposes the drf-spectacular OpenAPI schema, Swagger UI, and ReDoc views.

To add a new version (e.g. ``v2``), register another ``path`` entry that
includes the version's URLconf with its own application namespace::

    path("v2/accounts/", include(("accounts.api.urls", "v2"), namespace="v2")),
"""

from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns = [
    # OpenAPI schema + interactive documentation.
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "schema/swagger-ui/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "schema/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
    # Versioned API surfaces. Each version gets its own namespace so that
    # reverse lookups are unambiguous (e.g. ``v1:me``).
    path(
        "v1/accounts/",
        include(("accounts.api.urls", "v1"), namespace="v1"),
    ),
]