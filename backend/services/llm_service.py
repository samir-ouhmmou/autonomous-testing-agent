from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod

from backend.config import Settings


class LLMClient(ABC):
    """Provider-agnostic interface for JSON text generation."""

    @abstractmethod
    async def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        """Return a raw JSON string generated from the system and user prompts."""


class GeminiLLMClient(LLMClient):
    """Google Gemini implementation using the official google-genai SDK."""

    def __init__(self, api_key: str, model: str, timeout_seconds: int = 30) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds

    async def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        if not self.api_key or self.api_key == "your_api_key_here":
            raise RuntimeError(
                "LLM_API_KEY manquante. Renseignez votre cle API dans le fichier .env."
            )

        from google import genai
        from google.genai import types

        def _call() -> str:
            client = genai.Client(api_key=self.api_key)
            response = client.models.generate_content(
                model=self.model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                    temperature=0.2,
                ),
            )
            text = getattr(response, "text", None)
            if not text:
                raise RuntimeError("Le LLM a renvoye une reponse vide.")
            return text

        try:
            return await asyncio.wait_for(
                asyncio.to_thread(_call),
                timeout=self.timeout_seconds,
            )
        except asyncio.TimeoutError as exc:
            raise RuntimeError(
                f"Delai d'attente depasse lors de l'appel au LLM ({self.timeout_seconds}s)."
            ) from exc
        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError(f"Erreur lors de l'appel au LLM ({self.model}) : {exc}") from exc


def build_llm_client(settings: Settings) -> LLMClient:
    """Factory returning the configured LLM client (Gemini by default)."""
    return GeminiLLMClient(
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=min(settings.test_timeout_seconds, 60),
    )
