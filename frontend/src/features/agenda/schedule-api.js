import { request } from '../../shared/http-client.js';

/** F02 — grade semanal de aulas do período letivo vigente. */
export function fetchSchedule() {
  return request('/schedule');
}

/** Força ressincronização dos diários com o SUAP e atualiza o cache no Redis. */
export function syncSchedule() {
  return request('/schedule/sync', { method: 'POST' });
}
