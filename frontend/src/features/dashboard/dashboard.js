import { el } from '../../shared/dom.js';
import { formatPercent } from '../../shared/format.js';
import { renderNavbar } from '../../shared/navbar.js';
import { createDisciplineCard } from './discipline-card.js';
import { fetchDisciplines, syncDisciplines } from './disciplines-api.js';

const periodLabel = document.getElementById('period');
const syncMeta = document.getElementById('syncMeta');
const syncButton = document.getElementById('syncButton');
const overview = document.getElementById('overview');
const overallFrequency = document.getElementById('overallFrequency');
const disciplineCount = document.getElementById('disciplineCount');
const cards = document.getElementById('cards');
const stateBox = document.getElementById('state');

const timeFormat = new Intl.DateTimeFormat('pt-BR', { hour: '2-digit', minute: '2-digit' });
let hasLoadedOnce = false;

renderNavbar(document.getElementById('navbar'), 'dashboard');

function showToast(message) {
  const toast = el('div', { class: 'toast-msg', text: message, attrs: { role: 'alert' } });
  document.body.append(toast);
  setTimeout(() => toast.remove(), 5000);
}

function setSyncLoading(isLoading) {
  syncButton.disabled = isLoading;
  syncButton.classList.toggle('is-syncing', isLoading);
  const label = syncButton.querySelector('span');
  if (label) label.textContent = isLoading ? 'Sincronizando...' : 'Sincronizar';
}

function formatSyncTime(iso) {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  return `Sincronizado às ${timeFormat.format(date)}`;
}

function showState(message, { error = false, onRetry } = {}) {
  overview.hidden = true;
  cards.replaceChildren();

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

function render(data) {
  hasLoadedOnce = true;
  periodLabel.textContent = `ALUME · Período letivo ${data.periodo.codigo}`;
  const syncText = formatSyncTime(data.synced_at);
  syncMeta.textContent = syncText;
  syncMeta.hidden = !syncText;
  syncButton.hidden = false;

  if (data.total_disciplinas === 0) {
    showState('Não foram encontradas disciplinas para o período letivo atual.');
    return;
  }

  stateBox.hidden = true;
  overallFrequency.textContent = formatPercent(data.frequencia_geral);
  disciplineCount.textContent = String(data.total_disciplinas);
  overview.hidden = false;
  cards.replaceChildren(...data.disciplinas.map(createDisciplineCard));
}

async function load() {
  showState('Carregando disciplinas...');
  const slowTimer = setTimeout(() => {
    if (!stateBox.hidden) {
      stateBox.textContent = 'Conectando ao servidor. Na primeira tentativa isso pode levar alguns segundos...';
    }
  }, 5000);
  try {
    render(await fetchDisciplines());
  } catch (error) {
    if (error.status === 401) return; // sessão inválida: o http-client já redirecionou para o login
    showState(error.message, { error: true, onRetry: load });
  } finally {
    clearTimeout(slowTimer);
  }
}

async function handleSync() {
  setSyncLoading(true);
  try {
    render(await syncDisciplines());
  } catch (error) {
    if (error.status === 401) return;
    if (hasLoadedOnce) {
      showToast(error.message);
    } else {
      showState(error.message, { error: true, onRetry: load });
    }
  } finally {
    setSyncLoading(false);
  }
}

syncButton.addEventListener('click', handleSync);
load();
