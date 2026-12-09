import { el } from '../../shared/dom.js';
import { renderNavbar } from '../../shared/navbar.js';
import { fetchSchedule, syncSchedule } from './schedule-api.js';

const periodLabel = document.getElementById('period');
const syncMeta = document.getElementById('syncMeta');
const syncButton = document.getElementById('syncButton');
const stateBox = document.getElementById('state');
const agendaContent = document.getElementById('agendaContent');
const weekContainer = document.getElementById('week');
const monthLabel = document.getElementById('monthLabel');
const dayLabel = document.getElementById('dayLabel');
const classesContainer = document.getElementById('classes');

const JS_DAY_TO_KEY = ['domingo', 'segunda', 'terca', 'quarta', 'quinta', 'sexta', 'sabado'];
const KEY_TO_MONDAY_OFFSET = {
  segunda: 0,
  terca: 1,
  quarta: 2,
  quinta: 3,
  sexta: 4,
  sabado: 5,
  domingo: 6,
};
const timeFormat = new Intl.DateTimeFormat('pt-BR', { hour: '2-digit', minute: '2-digit' });
const monthYearFormat = new Intl.DateTimeFormat('pt-BR', { month: 'long', year: 'numeric' });
const fullDateFormat = new Intl.DateTimeFormat('pt-BR', { day: '2-digit', month: 'long' });

function getMondayOfWeek(referenceDate) {
  const monday = new Date(referenceDate.getFullYear(), referenceDate.getMonth(), referenceDate.getDate());
  const jsDay = monday.getDay(); // 0 = domingo, 1 = segunda...
  const diffToMonday = jsDay === 0 ? -6 : 1 - jsDay;
  monday.setDate(monday.getDate() + diffToMonday);
  return monday;
}

const currentMonday = getMondayOfWeek(new Date());
let scheduleData = null;
let selectedKey = null;

renderNavbar(document.getElementById('navbar'), 'agenda');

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
  agendaContent.hidden = true;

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

function createClassItem(aula) {
  const details = [el('div', { class: 'class-name', text: aula.disciplina })];

  if (aula.sala) {
    details.push(el('div', { class: 'room', text: aula.sala }));
  }
  if (aula.professores && aula.professores.length > 0) {
    details.push(el('div', { class: 'professors', text: aula.professores.join(', ') }));
  }

  return el('article', { class: 'class-item' }, [
    el('div', { class: 'time', text: aula.horario }),
    el('div', {}, details),
  ]);
}

function capitalize(text) {
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : '';
}

function getDateForDayKey(key) {
  const offset = KEY_TO_MONDAY_OFFSET[key] ?? 0;
  const date = new Date(currentMonday);
  date.setDate(currentMonday.getDate() + offset);
  return date;
}

function renderSelectedDay() {
  if (!scheduleData || !scheduleData.dias.length) return;

  const currentDay = scheduleData.dias.find((d) => d.chave === selectedKey) ?? scheduleData.dias[0];
  selectedKey = currentDay.chave;

  const selectedDate = getDateForDayKey(currentDay.chave);
  monthLabel.textContent = capitalize(monthYearFormat.format(selectedDate));

  weekContainer.style.gridTemplateColumns = `repeat(${scheduleData.dias.length}, minmax(0, 1fr))`;
  weekContainer.replaceChildren(
    ...scheduleData.dias.map((day) => {
      const isSelected = day.chave === selectedKey;
      const date = getDateForDayKey(day.chave);
      const btn = el(
        'button',
        {
          class: `day${isSelected ? ' selected' : ''}`,
          attrs: {
            type: 'button',
            'aria-pressed': isSelected ? 'true' : 'false',
            'aria-label': `${day.nome}, ${fullDateFormat.format(date)}`,
          },
        },
        [
          el('span', { text: day.abreviacao }),
          el('span', { class: 'day-date', text: String(date.getDate()) }),
        ],
      );
      btn.addEventListener('click', () => {
        selectedKey = day.chave;
        renderSelectedDay();
      });
      return btn;
    }),
  );

  dayLabel.textContent = `${currentDay.nome} · ${fullDateFormat.format(selectedDate)}`;

  if (currentDay.aulas.length === 0) {
    classesContainer.replaceChildren(
      el('p', { class: 'empty-day', text: 'Nenhuma aula programada para este dia.' }),
    );
    return;
  }

  classesContainer.replaceChildren(...currentDay.aulas.map(createClassItem));
}

function render(data) {
  scheduleData = data;
  periodLabel.textContent = `ALUME · Período letivo ${data.periodo.codigo}`;
  const syncText = formatSyncTime(data.synced_at);
  syncMeta.textContent = syncText;
  syncMeta.hidden = !syncText;
  syncButton.hidden = false;

  if (!data.dias || data.dias.length === 0) {
    showState('Não foram encontrados horários de aula para o período letivo atual.');
    return;
  }

  const todayKey = JS_DAY_TO_KEY[new Date().getDay()];
  if (!selectedKey || !data.dias.some((d) => d.chave === selectedKey)) {
    selectedKey = data.dias.some((d) => d.chave === todayKey) ? todayKey : data.dias[0].chave;
  }

  stateBox.hidden = true;
  agendaContent.hidden = false;
  renderSelectedDay();
}

async function load() {
  showState('Carregando agenda...');
  const slowTimer = setTimeout(() => {
    if (!stateBox.hidden) {
      stateBox.textContent = 'Conectando ao servidor. Na primeira tentativa isso pode levar alguns segundos...';
    }
  }, 5000);
  try {
    render(await fetchSchedule());
  } catch (error) {
    if (error.status === 401) return;
    showState(error.message, { error: true, onRetry: load });
  } finally {
    clearTimeout(slowTimer);
  }
}

async function handleSync() {
  setSyncLoading(true);
  try {
    render(await syncSchedule());
  } catch (error) {
    if (error.status === 401) return;
    if (scheduleData) {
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
