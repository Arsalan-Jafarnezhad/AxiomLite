"""URL configuration for the AxiomLite project."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import Http404
from django.urls import include, path, re_path


def trigger_error(request):
    """Trigger an exception for testing the Sentry integration."""
    division_by_zero = 1 / 0


def reject_legacy_auth_paths(request):
    """Return 404 for obsolete authentication URL slugs."""
    raise Http404


urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("accounts/", include("accounts.urls.allauth")),
    re_path(
        r"^(?:.*/)?[sS][iI][gG][nN][iI][nN](?:/.*)?$",
        reject_legacy_auth_paths,
        name="reject-legacy-signin",
    ),
    re_path(
        r"^(?:.*/)?[sS][iI][gG][nN][oO][uU][tT](?:/.*)?$",
        reject_legacy_auth_paths,
        name="reject-legacy-signout",
    ),
    re_path(
        r"^(?:.*/)?[sS][iI][gG][nN][uU][pP](?:/.*)?$",
        reject_legacy_auth_paths,
        name="reject-legacy-signup",
    ),
    path("", include("core.urls")),
    path("api/", include("configuration.api_urls")),
    path("catalog/", include("catalog.urls")),
    path("weblog/", include("weblog.urls")),
    path("questions/", include("questions.urls")),
    path("sentry-debug/", trigger_error),
]

if settings.DEBUG:
    if "debug_toolbar" in settings.INSTALLED_APPS:
        urlpatterns.insert(
                    0,
                    path("__debug__/", include("debug_toolbar.urls")),
                )
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
