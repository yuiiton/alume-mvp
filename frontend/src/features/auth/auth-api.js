import { request } from '../../shared/http-client.js';

/**
 * F01 — Autentica o estudante. Em caso de sucesso, o backend envia o JWT do Alume
 * em um cookie HttpOnly (inacessível ao JavaScript). Em caso de falha, lança ApiError.
 */
export function login(username, password) {
  return request('/auth/login', {
    method: 'POST',
    body: { username, password },
    redirectOnUnauthorized: false,
  });
}

/**
 * F05 — Encerra a sessão. Será usada pelo botão "Sair" nas telas autenticadas.
 */
export function logout() {
  return request('/auth/logout', { method: 'POST' });
}
