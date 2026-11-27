from openai import OpenAI
from django.conf import settings


ai_client = OpenAI(
    api_key=settings.CUSTOM_MODEL_API_KEY,
    base_url=settings.CUSTOM_MODEL_URL,
    timeout=120.0,
    max_retries=2,
)