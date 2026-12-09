import { API_BASE_URL } from './config.js';
import { redirectToLogin } from './auth-state.js';

/**
 * Erro lançado quando o backend responde com falha ou não é possível contatá-lo.
 * `code` segue o contrato do backend (ex.: INVALID_CREDENTIALS, SUAP_UNAVAILABLE)
 * ou NETWORK_ERROR quando a requisição nem chegou ao servidor.
 */
export class ApiError extends Error {
  constructor(message, { status = 0, code = 'UNKNOWN_ERROR' } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

/**
 * Cliente HTTP do Alume.
 * - Envia sempre o cookie da sessão (credentials: 'include').
 * - Traduz respostas de erro em ApiError.
 * - Em 401, redireciona para o login, a menos que `redirectOnUnauthorized` seja false
 *   (a própria tela de login usa false, pois ali 401 significa "credenciais inválidas").
 */
export async function request(path, { method = 'GET', body, redirectOnUnauthorized = true } = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      credentials: 'include',
      headers: body !== undefined ? { 'Content-Type': 'application/json' } : {},
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError('Não foi possível se comunicar com o servidor do Alume.', {
      code: 'NETWORK_ERROR',
    });
  }

  if (response.status === 401 && redirectOnUnauthorized) {
    redirectToLogin({ expired: true });
  }

  const data = response.status === 204 ? null : await response.json().catch(() => null);

  if (!response.ok) {
    const error = data?.error;
    throw new ApiError(error?.message ?? 'Ocorreu um erro inesperado. Tente novamente.', {
      status: response.status,
      code: error?.code ?? 'UNKNOWN_ERROR',
    });
  }

  return data;
}
