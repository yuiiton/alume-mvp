import { request } from '../../shared/http-client.js';

/** Consulta se a matrícula possui uma chave de API do Gemini configurada. */
export function fetchApiKeyStatus() {
  return request('/api-key');
}

/** Salva ou atualiza a chave de API do Gemini (criptografada no Redis, sem expiração). */
export function saveApiKey(apiKey) {
  return request('/api-key', {
    method: 'PUT',
    body: { api_key: apiKey },
  });
}

/** Remove a chave de API do Gemini associada à matrícula. */
export function deleteApiKey() {
  return request('/api-key', { method: 'DELETE' });
}

/** Envia uma mensagem ao Assistente de Frequência (Gemini + tool calling). */
export function sendChatMessage(message, history = []) {
  return request('/assistant/chat', {
    method: 'POST',
    body: { message, history },
  });
}
