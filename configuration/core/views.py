from openai import OpenAI
from django.conf import settings
from django.shortcuts import render
from django.views.generic import TemplateView
from configuration.ai import ai_client

class IndexView(TemplateView):
    template_name = "core/index.html"

    def get(self, request, *args, **kwargs):
        

        messages = [
            {
                "role": "system",
                "content": "Just say #33",
            },
            {
                "role": "user",
                "content": "hello, Just say #33",
            },
        ]

        try:
            response = ai_client.chat.completions.create(
                model=settings.CUSTOM_MODEL_NAME,
                messages=messages,
                temperature=0.7,
                top_p=1.0,
            )

            assistant_response = response.choices[0].message.content or ""

        except Exception as exc:
            assistant_response = f"AI request failed: {exc}"

        context = {
            "assistant_response": assistant_response,
        }

        return render(request, self.template_name, context)
