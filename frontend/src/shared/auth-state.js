// Rotas do frontend e redirecionamentos por estado de autenticação.
// O frontend nunca lê o JWT (ele está em um cookie HttpOnly): ele só descobre que a
// sessão acabou quando o backend responde 401, e então chama redirectToLogin().

export const routes = {
  login: new URL('../features/auth/login.html', import.meta.url).href,
  dashboard: new URL('../features/dashboard/dashboard.html', import.meta.url).href,
  agenda: new URL('../features/agenda/agenda.html', import.meta.url).href,
  assistant: new URL('../features/assistant/assistant.html', import.meta.url).href,
  feedback: new URL('../features/feedback/feedback.html', import.meta.url).href,
  feedbackInsights: new URL('../features/feedback/feedback-insights.html', import.meta.url).href,
  simulator(sigla) {
    const url = new URL('../features/simulator/simulator.html', import.meta.url);
    if (sigla) url.searchParams.set('sigla', sigla);
    return url.href;
  },
  detail(sigla) {
    const url = new URL('../features/dashboard/detail.html', import.meta.url);
    url.searchParams.set('sigla', sigla); // searchParams cuida da codificação de caracteres especiais
    return url.href;
  },
};

const SESSION_MARKER_KEY = 'alume_had_session';

export function markSessionActive() {
  try {
    localStorage.setItem(SESSION_MARKER_KEY, '1');
  } catch {
    // Armazenamento pode estar indisponível em navegação restrita.
  }
}

export function clearSessionMarker() {
  try {
    localStorage.removeItem(SESSION_MARKER_KEY);
  } catch {
    // Ignora falha de acesso ao storage.
  }
}

export function hadActiveSession() {
  try {
    return localStorage.getItem(SESSION_MARKER_KEY) === '1';
  } catch {
    return false;
  }
}

export function redirectToLogin({ expired = false } = {}) {
  clearSessionMarker();
  const url = new URL(routes.login);
  if (expired) url.searchParams.set('expired', '1');
  window.location.replace(url.href);
}

export function redirectToDashboard() {
  window.location.replace(routes.dashboard);
}
