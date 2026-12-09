import { request } from '../../shared/http-client.js';

/** F03 + F04 — disciplinas do período atual, com indicadores e já ordenadas por risco. */
export function fetchDisciplines() {
  return request('/disciplines');
}

/** Força ressincronização com o SUAP e renova o cache acadêmico de 5 horas. */
export function syncDisciplines() {
  return request('/disciplines/sync', { method: 'POST' });
}

/** Detalhamento de uma disciplina pela sigla. */
export function fetchDiscipline(sigla) {
  return request(`/disciplines/${encodeURIComponent(sigla)}`);
}
