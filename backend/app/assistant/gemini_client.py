"""Cliente HTTP assíncrono para a API REST do Google Gemini com suporte a tool calling."""

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.assistant.schemas import ChatMessage
from app.assistant.tools import TOOL_DECLARATIONS, AssistantToolbox
from app.auth.schemas import SessionUsuario
from app.core.config import Settings
from app.core.exceptions import (
    GeminiRateLimitError,
    GeminiTimeoutError,
    GeminiUnavailableError,
    InvalidGeminiApiKeyError,
)

logger = logging.getLogger(__name__)

_MAX_TOOL_ROUNDS = 5
_TRANSIENT_STATUSES = {502, 503, 504}
_MAX_TRANSIENT_RETRIES = 1

_SYSTEM_INSTRUCTION = (
    "Você é o Assistente de Frequência do Alume, voltado a estudantes do IFS (Campus Aracaju). "
    "Responda em português do Brasil, de forma clara, objetiva e amigável. "
    "Use sempre as ferramentas disponíveis para consultar dados reais de frequência, faltas restantes, "
    "alertas, grade semanal e simulações — nunca invente números, disciplinas ou horários. "
    "Quando apresentar resultados de simulação, deixe claro que é uma projeção hipotética e não altera os registros oficiais do SUAP. "
    "Lembre as regras do Alume: limite de faltas = piso(total_aulas * 0.25); risco estável (<50% do limite), "
    "em risco (50% a <80%) e crítico (>=80%); reprovação quando faltas > limite."
)


_PREFERRED_MODELS = (
    "gemini-flash-lite-latest",
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-flash-latest",
    "gemini-3.8-flash",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
)


@dataclass(frozen=True)
class GeminiReply:
    text: str
    tools_used: list[str]


class GeminiClient:
    def __init__(self, settings: Settings, http_client: httpx.AsyncClient | None = None) -> None:
        self._base_url = settings.gemini_base_url
        self._model = settings.gemini_model
        self._timeout = settings.gemini_timeout_seconds
        self._http_client = http_client

    async def generate_with_tools(
        self,
        *,
        api_key: str,
        session: SessionUsuario,
        message: str,
        history: list[ChatMessage],
        toolbox: AssistantToolbox,
    ) -> GeminiReply:
        contents: list[dict[str, Any]] = [
            {
                "role": "model" if msg.role == "assistant" else "user",
                "parts": [{"text": msg.content}],
            }
            for msg in history
        ]
        contents.append({"role": "user", "parts": [{"text": message}]})

        tools_used: list[str] = []

        for _ in range(_MAX_TOOL_ROUNDS + 1):
            payload = {
                "systemInstruction": {"parts": [{"text": _SYSTEM_INSTRUCTION}]},
                "contents": contents,
                "tools": [{"functionDeclarations": TOOL_DECLARATIONS}],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1024},
            }
            data = await self._call_generate_content(api_key, payload)

            candidates = data.get("candidates") or []
            if not candidates:
                raise GeminiUnavailableError()

            content = candidates[0].get("content") or {}
            parts = content.get("parts") or []
            function_calls = [p["functionCall"] for p in parts if "functionCall" in p]

            if not function_calls:
                text_chunks = [
                    p["text"]
                    for p in parts
                    if isinstance(p.get("text"), str) and not p.get("thought")
                ]
                reply_text = "\n".join(chunk.strip() for chunk in text_chunks if chunk.strip()).strip()
                if not reply_text:
                    raise GeminiUnavailableError()
                return GeminiReply(text=reply_text, tools_used=tools_used)

            contents.append({"role": "model", "parts": parts})

            response_parts: list[dict[str, Any]] = []
            for call in function_calls:
                fn_name = str(call.get("name", ""))
                fn_args = call.get("args") or {}
                if fn_name and fn_name not in tools_used:
                    tools_used.append(fn_name)
                result = await toolbox.execute(session, fn_name, fn_args)
                response_parts.append(
                    {
                        "functionResponse": {
                            "name": fn_name,
                            "response": {"result": result},
                        }
                    }
                )

            contents.append({"role": "user", "parts": response_parts})

        logger.warning("Limite de rodadas de tool calling do Gemini atingido.")
        raise GeminiUnavailableError()

    async def _call_generate_content(
        self,
        api_key: str,
        payload: dict[str, Any],
        *,
        model: str | None = None,
        allow_model_fallback: bool = True,
    ) -> dict[str, Any]:
        active_model = model or self._model
        path = f"/v1beta/models/{active_model}:generateContent"
        headers = {
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        }
        started = time.monotonic()
        try:
            response = await self._request("POST", path, headers=headers, json=payload)
        except GeminiTimeoutError:
            if allow_model_fallback:
                logger.warning(
                    "Modelo Gemini %r excedeu o timeout (%.1fs); tentando alternativa mais rápida.",
                    active_model,
                    time.monotonic() - started,
                )
                fallback = await self._discover_flash_model(api_key, exclude=active_model)
                if fallback is not None:
                    self._model = fallback
                    return await self._call_generate_content(
                        api_key, payload, model=fallback, allow_model_fallback=False
                    )
            raise

        if response.status_code in (404, 503) and allow_model_fallback:
            logger.warning(
                "Modelo Gemini %r retornou %s (%s); buscando alternativa disponível.",
                active_model,
                response.status_code,
                self._extract_error_detail(response),
            )
            fallback = await self._discover_flash_model(api_key, exclude=active_model)
            if fallback is not None:
                self._model = fallback
                return await self._call_generate_content(
                    api_key, payload, model=fallback, allow_model_fallback=False
                )

        if response.status_code in (401, 403):
            raise InvalidGeminiApiKeyError()

        if response.status_code == 429:
            raise GeminiRateLimitError()

        if response.status_code == 400:
            body_text = response.text.lower()
            if "api_key" in body_text or "api key" in body_text:
                raise InvalidGeminiApiKeyError()
            logger.warning("Gemini respondeu 400 inesperado: %s", self._extract_error_detail(response))
            raise GeminiUnavailableError()

        if response.status_code != 200:
            logger.warning(
                "Gemini respondeu status inesperado %s: %s",
                response.status_code,
                self._extract_error_detail(response),
            )
            raise GeminiUnavailableError()

        try:
            data = response.json()
        except ValueError as exc:
            raise GeminiUnavailableError() from exc

        if not isinstance(data, dict):
            raise GeminiUnavailableError()
        return data

    async def _discover_flash_model(self, api_key: str, *, exclude: str) -> str | None:
        """Consulta GET /v1beta/models para encontrar um modelo Flash compatível caso o padrão dê 404."""
        try:
            response = await self._request(
                "GET",
                "/v1beta/models",
                headers={"x-goog-api-key": api_key},
            )
        except (GeminiUnavailableError, GeminiTimeoutError):
            return None

        if response.status_code != 200:
            return None

        try:
            models = (response.json() or {}).get("models") or []
        except ValueError:
            return None

        supported: list[str] = []
        for item in models:
            if not isinstance(item, dict):
                continue
            methods = item.get("supportedGenerationMethods") or []
            if "generateContent" not in methods:
                continue
            name = str(item.get("name", "")).removeprefix("models/")
            if name and name != exclude:
                supported.append(name)

        for preferred in _PREFERRED_MODELS:
            if preferred in supported:
                return preferred

        for name in supported:
            if "flash" in name.lower():
                return name

        return supported[0] if supported else None

    @staticmethod
    def _extract_error_detail(response: httpx.Response) -> str:
        try:
            err = (response.json() or {}).get("error") or {}
            msg = err.get("message")
            if isinstance(msg, str) and msg.strip():
                return msg.strip()[:200]
        except ValueError:
            pass
        return response.text.strip()[:200] or "sem detalhes"

    async def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        attempts = _MAX_TRANSIENT_RETRIES + 1 if method == "POST" else 1
        last_response: httpx.Response | None = None

        for attempt in range(attempts):
            try:
                if self._http_client is not None:
                    response = await self._http_client.request(method, path, **kwargs)
                else:
                    async with httpx.AsyncClient(base_url=self._base_url, timeout=self._timeout) as client:
                        response = await client.request(method, path, **kwargs)
            except httpx.TimeoutException as exc:
                # Timeout já aguardou todo o limite configurado; evita multiplicar a espera por 3x.
                logger.warning("Timeout na comunicação com o Gemini: %s", type(exc).__name__)
                raise GeminiTimeoutError() from exc
            except httpx.TransportError as exc:
                logger.warning("Falha de comunicação com o Gemini: %s", type(exc).__name__)
                if attempt < attempts - 1:
                    await asyncio.sleep(0.4 * (attempt + 1))
                    continue
                raise GeminiUnavailableError() from exc

            last_response = response
            if response.status_code in _TRANSIENT_STATUSES and attempt < attempts - 1:
                await asyncio.sleep(0.4 * (attempt + 1))
                continue
            return response

        assert last_response is not None
        return last_response
