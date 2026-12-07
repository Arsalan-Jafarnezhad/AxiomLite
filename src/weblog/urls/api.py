from django.urls import include, path

from weblog.views.api import MarkdownPreviewView

urlpatterns = [
    path(
        "api/markdown/preview/",
        MarkdownPreviewView.as_view(),
        name="markdown-preview",
    ),
    path("api/", include("weblog.api.urls")),
]
