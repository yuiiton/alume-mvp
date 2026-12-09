import { redirectToDashboard, routes } from '../../shared/auth-state.js';
import { el } from '../../shared/dom.js';
import { formatPercent, RISK_LABELS } from '../../shared/format.js';
import { renderNavbar } from '../../shared/navbar.js';
import { fetchDiscipline } from './disciplines-api.js';

const card = document.getElementById('detailCard');
const content = document.getElementById('content');
const stateBox = document.getElementById('state');

renderNavbar(document.getElementById('navbar'), 'dashboard');

const sigla = new URLSearchParams(window.location.search).get('sigla');

function showState(message, { error = false, onRetry } = {}) {
  content.hidden = true;

  const children = [];
  if (onRetry) {
    const retry = el('button', { class: 'btn-retry', text: 'Tentar novamente', attrs: { type: 'button' } });
    retry.addEventListener('click', onRetry);
    children.push(retry);
  }

  stateBox.className = error ? 'state state--error' : 'state';
  stateBox.setAttribute('role', error ? 'alert' : 'status');
  stateBox.replaceChildren(message, ...children);
  stateBox.hidden = false;
}

function render(d) {
  document.title = `Alume — ${d.nome}`;
  card.dataset.risk = d.risco;

  document.getElementById('title').textContent = d.nome;
  document.getElementById('riskBadge').textContent = RISK_LABELS[d.risco] ?? d.risco;
  document.getElementById('simulateLink').href = routes.simulator(d.sigla);
  document.getElementById('frequency').textContent = formatPercent(d.frequencia);
  document.getElementById('totalClasses').textContent = String(d.total_aulas);
  document.getElementById('absences').textContent = String(d.faltas);
  document.getElementById('remaining').textContent = String(d.faltas_restantes);

  const consumed = formatPercent(d.percentual_limite_consumido);
  const note = document.getElementById('limitNote');
  note.replaceChildren(`Limite de faltas: ${d.limite_faltas} · ${consumed} do limite consumido`);
  if (d.acima_do_limite) {
    note.append(' · ', el('span', { class: 'over', text: 'limite ultrapassado' }));
  }

  stateBox.hidden = true;
  content.hidden = false;
}

async function load() {
  if (!sigla) {
    redirectToDashboard();
    return;
  }

  showState('Carregando detalhes...');
  try {
    render(await fetchDiscipline(sigla));
  } catch (error) {
    if (error.status === 401) return; // sessão inválida: já redirecionado para o login
    if (error.status === 404) {
      showState(error.message, { error: true });
      return;
    }
    showState(error.message, { error: true, onRetry: load });
  }
}

document.getElementById('backLink').href = routes.dashboard;
load();
