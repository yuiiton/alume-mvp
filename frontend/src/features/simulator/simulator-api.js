import { request } from '../../shared/http-client.js';

/** Executa simulação de ausências futuras usando os dados em cache no Redis. */
export function simulateAbsences(sigla, faltasSimuladas) {
  return request('/simulator', {
    method: 'POST',
    body: { sigla, faltas_simuladas: faltasSimuladas },
  });
}
