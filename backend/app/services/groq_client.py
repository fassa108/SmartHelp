"""
Client Groq partagé par les services audio, vision et diagnostic.
"""

from functools import lru_cache
from groq import Groq
from app.config import settings


@lru_cache(maxsize=1)
def get_groq_client() -> Groq:
    if not settings.GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY non définie")
    return Groq(api_key=settings.GROQ_API_KEY, timeout=60, max_retries=2)
