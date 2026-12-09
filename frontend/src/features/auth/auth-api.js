import { clearSessionMarker, markSessionActive } from '../../shared/auth-state.js';
import { request } from '../../shared/http-client.js';

/**
 * F01 — Autentica o estudante. Em caso de sucesso, o backend envia o JWT do Alume
 * em um cookie HttpOnly (inacessível ao JavaScript). Em caso de falha, lança ApiError.
 */
export async function login(username, password) {
  const result = await request('/auth/login', {
    method: 'POST',
    body: { username, password },
    redirectOnUnauthorized: false,
  });
  markSessionActive();
  return result;
}

/**
 * F05 — Encerra a sessão. Será usada pelo botão "Sair" nas telas autenticadas.
 */
export async function logout() {
  const result = await request('/auth/logout', { method: 'POST' });
  clearSessionMarker();
  return result;
}
