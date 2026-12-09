import { request } from '../../shared/http-client.js';

/** Retorna as 10 perguntas, respostas já enviadas (se houver) e permissão de insights. */
export function fetchMyFeedback() {
  return request('/feedback/me');
}

/** Cria ou atualiza as respostas de feedback da matrícula autenticada. */
export function saveMyFeedback(answers) {
  return request('/feedback/me', {
    method: 'PUT',
    body: { answers },
  });
}

/** Retorna insights consolidados (restrito à matrícula 202610030024). */
export function fetchFeedbackInsights() {
  return request('/feedback/insights');
}
