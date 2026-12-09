import { routes } from '../../shared/auth-state.js';
import { el } from '../../shared/dom.js';
import { formatPercent } from '../../shared/format.js';
import { renderNavbar } from '../../shared/navbar.js';
import { fetchFeedbackInsights } from './feedback-api.js';

const stateBox = document.getElementById('state');
const insightsContent = document.getElementById('insightsContent');
const insightsMeta = document.getElementById('insightsMeta');
const refreshButton = document.getElementById('refreshButton');
const kpiGrid = document.getElementById('kpiGrid');
const questionsGrid = document.getElementById('questionsGrid');
const backToFeedback = document.getElementById('backToFeedback');

const dateTimeFormat = new Intl.DateTimeFormat('pt-BR', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
});

renderNavbar(document.getElementById('navbar'), 'feedback');
backToFeedback.href = routes.feedback;

function showState(message, { error = false, onRetry } = {}) {
  insightsContent.hidden = true;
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

function formatScore(value) {
  return value === null || value === undefined ? '—' : `${value.toFixed(1).replace('.', ',')} / 5`;
}

function createKpi(label, value, { accent = false, sub = '' } = {}) {
  const nodes = [
    el('div', { class: 'insights-kpi-label', text: label }),
    el('div', { class: `insights-kpi-value${accent ? ' accent' : ''}`, text: value }),
  ];
  if (sub) nodes.push(el('div', { class: 'insights-kpi-sub', text: sub }));
  return el('article', { class: 'insights-kpi' }, nodes);
}

function createQuestionCard(q) {
  const card = el('article', { class: `insight-card${q.type === 'text' ? ' is-wide' : ''}` });

  const badgeText =
    q.type === 'scale' && q.average !== null
      ? `Média ${formatScore(q.average)}`
      : `${q.total_answers} ${q.total_answers === 1 ? 'resposta' : 'respostas'}`;

  card.append(
    el('div', { class: 'insight-card-head' }, [
      el('div', {}, [
        el('div', { class: 'feedback-q-tag', text: `Pergunta ${q.number}` }),
        el('h2', { class: 'insight-card-title', text: q.title }),
      ]),
      el('span', { class: 'badge-state', text: badgeText }),
    ]),
  );

  if (q.type === 'text') {
    if (!q.comments || q.comments.length === 0) {
      card.append(el('p', { class: 'empty-day mb-0', text: 'Nenhum comentário enviado até o momento.' }));
      return card;
    }

    const list = el('div', { class: 'insight-comments' });
    for (const comment of q.comments) {
      list.append(
        el('div', { class: 'insight-comment' }, [
          el('div', { text: comment.text }),
          el('div', {
            class: 'insight-comment-date',
            text: `Atualizado em ${dateTimeFormat.format(new Date(comment.updated_at))}`,
          }),
        ]),
      );
    }
    card.append(list);
    return card;
  }

  const bars = el('div', { class: 'insight-bars' });
  for (const item of q.breakdown || []) {
    const labelText = q.type === 'scale' ? `Nota ${item.label}` : item.label;
    const fill = el('div', { class: 'insight-bar-fill' });
    fill.style.width = `${Math.min(Math.max(item.percentage, 0), 100)}%`;

    bars.append(
      el('div', { class: 'insight-bar-row' }, [
        el('div', { class: 'insight-bar-meta' }, [
          el('span', { text: labelText }),
          el('strong', { text: `${item.count} (${formatPercent(item.percentage)})` }),
        ]),
        el('div', { class: 'insight-bar-track' }, [fill]),
      ]),
    );
  }

  card.append(bars);
  return card;
}

function render(data) {
  refreshButton.hidden = false;
  if (data.last_updated_at) {
    insightsMeta.textContent = `Última resposta registrada em ${dateTimeFormat.format(new Date(data.last_updated_at))}`;
    insightsMeta.hidden = false;
  } else {
    insightsMeta.textContent = 'Visão consolidada das respostas coletadas no MVP.';
    insightsMeta.hidden = false;
  }

  if (data.total_responses === 0) {
    showState('Ainda não há respostas de feedback registradas.');
    return;
  }

  const h = data.highlights || {};
  kpiGrid.replaceChildren(
    createKpi('Total de respostas', String(data.total_responses), { accent: true }),
    createKpi('Nota geral média', formatScore(h.average_rating), { accent: true }),
    createKpi('Clareza dos dados', formatScore(h.average_clarity)),
    createKpi('Recomendariam o Alume', formatPercent(h.recommendation_rate)),
    createKpi('Mais fácil que o SUAP', formatPercent(h.suap_improvement_rate)),
    createKpi('Recurso mais útil', h.top_feature || '—'),
  );

  questionsGrid.replaceChildren(...(data.questions || []).map(createQuestionCard));
  stateBox.hidden = true;
  insightsContent.hidden = false;
}

async function load() {
  showState('Carregando insights...');
  refreshButton.disabled = true;
  try {
    render(await fetchFeedbackInsights());
  } catch (error) {
    if (error.status === 401) return;
    if (error.status === 403) {
      refreshButton.hidden = true;
      showState(error.message, { error: true });
      return;
    }
    showState(error.message, { error: true, onRetry: load });
  } finally {
    refreshButton.disabled = false;
  }
}

refreshButton.addEventListener('click', load);
load();
