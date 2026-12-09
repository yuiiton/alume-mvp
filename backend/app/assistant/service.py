"""Orquestração do chat com o Assistente de Frequência."""

from app.api_keys.service import ApiKeyService
from app.assistant.gemini_client import GeminiClient
from app.assistant.schemas import ChatMessage, ChatResponse
from app.assistant.tools import AssistantToolbox
from app.auth.schemas import SessionUsuario
from app.core.exceptions import ApiKeyNotConfiguredError


class AssistantService:
    def __init__(
        self,
        api_keys: ApiKeyService,
        gemini: GeminiClient,
        toolbox: AssistantToolbox,
    ) -> None:
        self._api_keys = api_keys
        self._gemini = gemini
        self._toolbox = toolbox

    async def chat(
        self,
        session: SessionUsuario,
        message: str,
        history: list[ChatMessage],
    ) -> ChatResponse:
        api_key = await self._api_keys.get_decrypted(session.matricula)
        if not api_key:
            raise ApiKeyNotConfiguredError()

        reply = await self._gemini.generate_with_tools(
            api_key=api_key,
            session=session,
            message=message,
            history=history,
            toolbox=self._toolbox,
        )
        return ChatResponse(reply=reply.text, tools_used=reply.tools_used)
