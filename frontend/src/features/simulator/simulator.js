import { el } from '../../shared/dom.js';
import { formatCount, formatPercent, RISK_LABELS } from '../../shared/format.js';
import { renderNavbar } from '../../shared/navbar.js';
import { fetchDisciplines } from '../dashboard/disciplines-api.js';
import { simulateAbsences } from './simulator-api.js';

const periodLabel = document.getElementById('period');
const stateBox = document.getElementById('state');
const simulatorContent = document.getElementById('simulatorContent');
const form = document.getElementById('simulationForm');
const disciplineSelect = document.getElementById('discipline');
const extraAbsencesInput = document.getElementById('extraAbsences');

const resultPanel = document.getElementById('resultPanel');
const resultDiscipline = document.getElementById('resultDiscipline');
const resultStatus = document.getElementById('resultStatus');
const projectedFrequency = document.getElementById('projectedFrequency');
const projectedLabel = document.getElementById('projectedLabel');
const frequencyProgress = document.getElementById('frequencyProgress');
const frequencyBar = document.getElementById('frequencyBar');
const projectedAbsences = document.getElementById('projectedAbsences');
const remainingAbsences = document.getElementById('remainingAbsences');
const resultMessage = document.getElementById('resultMessage');

const requestedSigla = new URLSearchParams(window.location.search).get('sigla');

let debounceTimer = null;
let requestCounter = 0;

renderNavbar(document.getElementById('navbar'), 'simulator');

function showState(message, { error = false, onRetry } = {}) {
  simulatorContent.hidden = true;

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

function showInvalidInput(message) {
  extraAbsencesInput.setCustomValidity(message);
  extraAbsencesInput.setAttribute('aria-invalid', 'true');
  resultPanel.dataset.risk = 'em_risco';
  resultStatus.textContent = 'Revise o valor';
  projectedFrequency.textContent = '—';
  projectedLabel.textContent = 'frequência projetada';
  projectedAbsences.textContent = '—';
  remainingAbsences.textContent = '—';
  frequencyBar.style.width = '0%';
  frequencyProgress.setAttribute('aria-valuenow', '0');
  resultMessage.textContent = message;
}

function renderResult(sim) {
  resultPanel.dataset.risk = sim.risco;
  resultDiscipline.textContent = sim.nome;
  resultStatus.textContent = RISK_LABELS[sim.risco] ?? sim.risco;

  const clamped = sim.frequencia_projetada === null ? 0 : Math.min(Math.max(sim.frequencia_projetada, 0), 100);
  projectedFrequency.textContent = formatPercent(sim.frequencia_projetada);
  projectedLabel.textContent = `frequência projetada (atual: ${formatPercent(sim.frequencia_atual)} · ${sim.aulas_cumpridas_projetadas} aulas cumpridas)`;
  frequencyBar.style.width = `${clamped}%`;
  frequencyProgress.setAttribute('aria-valuenow', String(Math.round(clamped)));

  projectedAbsences.textContent = String(sim.faltas_acumuladas);
  remainingAbsences.textContent = String(sim.faltas_restantes);

  if (sim.acima_do_limite) {
    resultMessage.textContent = `O cenário ultrapassa o limite de ${sim.limite_faltas} faltas em ${formatCount(sim.ultrapassou_em, 'falta', 'faltas')}.`;
  } else if (sim.risco === 'critico' || sim.risco === 'em_risco') {
    resultMessage.textContent = `Atenção: restam ${formatCount(sim.faltas_restantes, 'falta', 'faltas')} até o limite de ${sim.limite_faltas}.`;
  } else {
    resultMessage.textContent = `Você ainda pode ter ${formatCount(sim.faltas_restantes, 'falta', 'faltas')} sem ultrapassar o limite de ${sim.limite_faltas}.`;
  }
}

async function runSimulation() {
  const sigla = disciplineSelect.value;
  if (!sigla) return;

  const raw = extraAbsencesInput.value.trim();
  const value = Number(raw);
  if (raw === '' || !Number.isInteger(value) || value < 0 || value > 1000) {
    showInvalidInput('Informe um número inteiro entre 0 e 1000.');
    return;
  }

  extraAbsencesInput.setCustomValidity('');
  extraAbsencesInput.removeAttribute('aria-invalid');

  const currentRequest = ++requestCounter;
  try {
    const result = await simulateAbsences(sigla, value);
    if (currentRequest !== requestCounter) return;
    renderResult(result);
  } catch (error) {
    if (error.status === 401) return;
    if (currentRequest !== requestCounter) return;
    resultPanel.dataset.risk = 'critico';
    resultStatus.textContent = 'Erro';
    resultMessage.textContent = error.message;
  }
}

function scheduleSimulation() {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(runSimulation, 150);
}

async function load() {
  showState('Carregando disciplinas...');
  try {
    const data = await fetchDisciplines();
    periodLabel.textContent = `ALUME · Período letivo ${data.periodo.codigo}`;

    if (!data.disciplinas || data.disciplinas.length === 0) {
      showState('Não foram encontradas disciplinas para simular no período letivo atual.');
      return;
    }

    disciplineSelect.replaceChildren(
      ...data.disciplinas.map((d) => el('option', { text: d.nome, attrs: { value: d.sigla } })),
    );

    if (requestedSigla) {
      const match = data.disciplinas.find(
        (d) => d.sigla.toLowerCase() === requestedSigla.trim().toLowerCase(),
      );
      if (match) disciplineSelect.value = match.sigla;
    }

    stateBox.hidden = true;
    simulatorContent.hidden = false;
    await runSimulation();
  } catch (error) {
    if (error.status === 401) return;
    showState(error.message, { error: true, onRetry: load });
  }
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  clearTimeout(debounceTimer);
  runSimulation();
});

disciplineSelect.addEventListener('change', () => {
  clearTimeout(debounceTimer);
  runSimulation();
});

extraAbsencesInput.addEventListener('input', scheduleSimulation);

load();
