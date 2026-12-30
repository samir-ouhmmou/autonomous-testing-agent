from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import Optional

import httpx

from backend.config import Settings

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"


class LLMClient(ABC):
    """Provider-agnostic interface for JSON and chat generation."""

    provider_name: str = "custom"
    model: str = "custom"

    @abstractmethod
    async def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        """Return a raw JSON string generated from the system and user prompts."""

    async def chat(self, system_prompt: str, messages: list[dict[str, str]]) -> str:
        """Return a natural-language assistant reply from conversation messages."""
        transcript = "\n".join(f"{m['role']}: {m['content']}" for m in messages)
        return await self.generate_json(system_prompt, transcript)


def _check_api_key(api_key: str) -> None:
    if not api_key or api_key == "your_api_key_here":
        raise RuntimeError(
            "LLM_API_KEY manquante. Copiez .env.example vers .env et renseignez votre cle API."
        )


class GeminiLLMClient(LLMClient):
    """Google Gemini implementation using the official google-genai SDK."""

    provider_name = "gemini"

    def __init__(self, api_key: str, model: str, timeout_seconds: int = 30) -> None:
        self.api_key = api_key
        self.model = model or DEFAULT_GEMINI_MODEL
        self.timeout_seconds = timeout_seconds

    async def _call_gemini(
        self,
        system_prompt: str,
        contents: str | list[dict[str, str]],
        json_mode: bool,
    ) -> str:
        _check_api_key(self.api_key)
        from google import genai
        from google.genai import types

        def _call() -> str:
            client = genai.Client(api_key=self.api_key)
            cfg_kwargs: dict = {
                "system_instruction": system_prompt,
                "temperature": 0.2 if json_mode else 0.4,
            }
            if json_mode:
                cfg_kwargs["response_mime_type"] = "application/json"

            payload = (
                contents
                if isinstance(contents, str)
                else "\n".join(
                    f"{'Utilisateur' if m['role'] == 'user' else 'Assistant'}: {m['content']}"
                    for m in contents
                )
            )
            response = client.models.generate_content(
                model=self.model,
                contents=payload,
                config=types.GenerateContentConfig(**cfg_kwargs),
            )
            text = getattr(response, "text", None)
            if not text:
                raise RuntimeError("Le LLM a renvoye une reponse vide.")
            return text

        try:
            return await asyncio.wait_for(asyncio.to_thread(_call), timeout=self.timeout_seconds)
        except asyncio.TimeoutError as exc:
            raise RuntimeError(
                f"Delai d'attente depasse lors de l'appel Gemini ({self.timeout_seconds}s)."
            ) from exc
        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError(f"Erreur Gemini ({self.model}) : {exc}") from exc

    async def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        return await self._call_gemini(system_prompt, user_prompt, json_mode=True)

    async def chat(self, system_prompt: str, messages: list[dict[str, str]]) -> str:
        return await self._call_gemini(system_prompt, messages, json_mode=False)


class OpenAICompatibleLLMClient(LLMClient):
    """HTTP client for OpenAI-compatible APIs (Groq, OpenAI)."""

    def __init__(
        self,
        provider_name: str,
        endpoint_url: str,
        api_key: str,
        model: str,
        timeout_seconds: int = 30,
    ) -> None:
        self.provider_name = provider_name
        self.endpoint_url = endpoint_url
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds

    async def _post(self, messages: list[dict[str, str]], json_mode: bool) -> str:
        _check_api_key(self.api_key)
        body: dict = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2 if json_mode else 0.4,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.post(self.endpoint_url, headers=headers, json=body)
        except httpx.TimeoutException as exc:
            raise RuntimeError(
                f"Delai d'attente depasse lors de l'appel {self.provider_name} ({self.timeout_seconds}s)."
            ) from exc
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Erreur reseau {self.provider_name} : {exc}") from exc

        if response.status_code >= 400:
            detail = response.text[:400]
            try:
                err_json = response.json()
                detail = err_json.get("error", {}).get("message", detail)
            except Exception:
                pass
            raise RuntimeError(
                f"Erreur {self.provider_name} ({self.model}, HTTP {response.status_code}) : {detail}"
            )

        data = response.json()
        choices = data.get("choices") or []
        content = choices[0].get("message", {}).get("content", "") if choices else ""
        if not content:
            raise RuntimeError(f"Le LLM {self.provider_name} a renvoye une reponse vide.")
        return content

    async def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        return await self._post(messages, json_mode=True)

    async def chat(self, system_prompt: str, messages: list[dict[str, str]]) -> str:
        full_messages = [{"role": "system", "content": system_prompt}]
        for msg in messages:
            role = "assistant" if msg.get("role") == "assistant" else "user"
            full_messages.append({"role": role, "content": str(msg.get("content", ""))})
        return await self._post(full_messages, json_mode=False)


def detect_provider(settings: Settings) -> str:
    configured = (settings.llm_provider or "auto").strip().lower()
    if configured in {"gemini", "groq", "openai"}:
        return configured
    key = settings.llm_api_key or ""
    if key.startswith("gsk_"):
        return "groq"
    if key.startswith("sk-"):
        return "openai"
    return "gemini"


def resolve_model_for_provider(provider: str, model: Optional[str]) -> str:
    cleaned = (model or "").strip()
    if provider == "groq":
        if not cleaned or cleaned.startswith("gemini-") or cleaned.startswith("gpt-"):
            return DEFAULT_GROQ_MODEL
        return cleaned
    if provider == "openai":
        if not cleaned or cleaned.startswith("gemini-") or cleaned.startswith("llama-"):
            return DEFAULT_OPENAI_MODEL
        return cleaned
    if not cleaned or cleaned.startswith("llama-") or cleaned.startswith("gpt-"):
        return DEFAULT_GEMINI_MODEL
    return cleaned


def build_llm_client(settings: Settings) -> LLMClient:
    """Factory returning the configured LLM client (auto-detects Groq/OpenAI/Gemini)."""
    provider = detect_provider(settings)
    model = resolve_model_for_provider(provider, settings.llm_model)
    timeout = min(settings.test_timeout_seconds, 60)

    if provider == "groq":
        return OpenAICompatibleLLMClient(
            provider_name="groq",
            endpoint_url=GROQ_CHAT_URL,
            api_key=settings.llm_api_key,
            model=model,
            timeout_seconds=timeout,
        )
    if provider == "openai":
        return OpenAICompatibleLLMClient(
            provider_name="openai",
            endpoint_url=OPENAI_CHAT_URL,
            api_key=settings.llm_api_key,
            model=model,
            timeout_seconds=timeout,
        )
    return GeminiLLMClient(
        api_key=settings.llm_api_key,
        model=model,
        timeout_seconds=timeout,
    )
