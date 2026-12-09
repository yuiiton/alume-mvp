// URL base do backend do Alume.
// - Localmente (start.bat na porta 5500): aponta direto para http://localhost:8000.
// - Em produção (Vercel): usa o proxy '/api' no mesmo domínio para preservar cookies SameSite=Lax.
const isLocalDev =
  (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') &&
  window.location.port === '5500';

export const API_BASE_URL = isLocalDev ? 'http://localhost:8000' : '/api';
