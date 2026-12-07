from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.views import View

from weblog.services.image_upload import save_article_image
from weblog.utils.markdown import render_markdown


class ArticleImageUploadView(
    LoginRequiredMixin,
    View,
):

    def post(self, request, *args, **kwargs):

        image = request.FILES.get("image")

        if not image:
            return JsonResponse(
                {
                    "error": "No image provided."
                },
                status=400,
            )

        if not image.content_type.startswith(
            "image/"
        ):
            return JsonResponse(
                {
                    "error": "File must be an image."
                },
                status=400,
            )

        if image.size > 10 * 1024 * 1024:
            return JsonResponse(
                {
                    "error": "Image is too large."
                },
                status=400,
            )

        url = save_article_image(image)

        return JsonResponse(
            {
                "url": url,
            }
        )


class MarkdownPreviewView(LoginRequiredMixin, View):
    """Render Markdown for the authenticated editor preview."""

    http_method_names = ["post"]
    max_content_length = 250_000

    def post(self, request, *args, **kwargs):
        content = request.POST.get("content", "")

        if len(content) > self.max_content_length:
            return JsonResponse(
                {"error": "Markdown content is too large."},
                status=413,
            )

        return JsonResponse(
            {"html": render_markdown(content)},
        )
