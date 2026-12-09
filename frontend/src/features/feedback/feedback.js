import { routes } from '../../shared/auth-state.js';
import { el } from '../../shared/dom.js';
import { renderNavbar } from '../../shared/navbar.js';
import { fetchMyFeedback, saveMyFeedback } from './feedback-api.js';

const stateBox = document.getElementById('state');
const feedbackContent = document.getElementById('feedbackContent');
const statusBanner = document.getElementById('statusBanner');
const insightsLink = document.getElementById('insightsLink');
const form = document.getElementById('feedbackForm');
const questionList = document.getElementById('questionList');
const submitButton = document.getElementById('submitFeedbackButton');
const submitNotice = document.getElementById('submitNotice');

const dateTimeFormat = new Intl.DateTimeFormat('pt-BR', {
  day: '2-digit',
  month: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
});

let questionsData = [];
let hasSubmittedBefore = false;

renderNavbar(document.getElementById('navbar'), 'feedback');
insightsLink.href = routes.feedbackInsights;

function showState(message, { error = false, onRetry } = {}) {
  feedbackContent.hidden = true;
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

function showSubmitNotice(message, type = null) {
  submitNotice.textContent = message;
  submitNotice.classList.remove('notice--success', 'notice--error');
  if (type) submitNotice.classList.add(`notice--${type}`);
}

function renderStatusBanner(submitted, updatedAt) {
  if (!submitted) {
    statusBanner.hidden = true;
    submitButton.textContent = 'Enviar feedback';
    return;
  }

  const when = updatedAt ? dateTimeFormat.format(new Date(updatedAt)) : '';
  statusBanner.replaceChildren(
    el('span', {}, [
      el('i', { class: 'bi bi-check-circle-fill me-2', attrs: { 'aria-hidden': 'true' } }),
      when
        ? `Feedback salvo em ${when}. Você pode editar suas respostas e atualizar quando quiser.`
        : 'Feedback salvo. Você pode editar suas respostas e atualizar quando quiser.',
    ]),
  );
  statusBanner.hidden = false;
  submitButton.textContent = 'Atualizar feedback';
}

function buildQuestionField(q, savedValue) {
  const card = el('article', { class: 'feedback-question', dataset: { questionId: q.id } }, [
    el('div', { class: 'feedback-question-head' }, [
      el('span', { class: 'feedback-q-tag', text: `Pergunta ${q.number} · ${q.title}` }),
      el('span', { class: 'feedback-q-req', text: q.required ? 'Obrigatória' : 'Opcional' }),
    ]),
    el('p', { class: 'feedback-q-prompt', text: q.prompt }),
  ]);

  if (q.type === 'scale') {
    const group = el('div', { class: 'scale-group', attrs: { role: 'radiogroup', 'aria-label': q.prompt } });
    for (let score = q.scale_min; score <= q.scale_max; score += 1) {
      const inputId = `${q.id}_${score}`;
      const input = el('input', {
        attrs: {
          id: inputId,
          type: 'radio',
          name: q.id,
          value: String(score),
          ...(savedValue === score ? { checked: 'checked' } : {}),
        },
      });
      input.addEventListener('change', () => card.classList.remove('is-invalid'));
      group.append(
        el('div', { class: 'scale-option' }, [
          input,
          el('label', { class: 'scale-label', text: String(score), attrs: { for: inputId } }),
        ]),
      );
    }
    card.append(
      group,
      el('div', { class: 'scale-legend' }, [
        el('span', { text: '1 · Muito ruim' }),
        el('span', { text: '5 · Excelente' }),
      ]),
    );
    return card;
  }

  if (q.type === 'choice') {
    const group = el('div', { class: 'choice-group', attrs: { role: 'radiogroup', 'aria-label': q.prompt } });
    q.options.forEach((option, idx) => {
      const inputId = `${q.id}_${idx}`;
      const input = el('input', {
        attrs: {
          id: inputId,
          type: 'radio',
          name: q.id,
          value: option,
          ...(savedValue === option ? { checked: 'checked' } : {}),
        },
      });
      input.addEventListener('change', () => card.classList.remove('is-invalid'));
      group.append(
        el('div', { class: 'choice-option' }, [
          input,
          el('label', { class: 'choice-label', text: option, attrs: { for: inputId } }),
        ]),
      );
    });
    card.append(group);
    return card;
  }

  const textarea = el('textarea', {
    class: 'feedback-textarea',
    attrs: {
      id: q.id,
      name: q.id,
      maxlength: String(q.max_length || 1000),
      placeholder: 'Escreva sua opinião aqui (opcional)...',
      'aria-label': q.prompt,
    },
  });
  textarea.value = typeof savedValue === 'string' ? savedValue : '';
  card.append(textarea);
  return card;
}

function collectAnswers() {
  const answers = {};
  let firstInvalidCard = null;

  for (const q of questionsData) {
    const card = questionList.querySelector(`[data-question-id="${q.id}"]`);
    card?.classList.remove('is-invalid');

    if (q.type === 'scale') {
      const checked = form.querySelector(`input[name="${q.id}"]:checked`);
      if (!checked) {
        if (q.required) {
          card?.classList.add('is-invalid');
          firstInvalidCard ??= card;
        }
        continue;
      }
      answers[q.id] = Number(checked.value);
    } else if (q.type === 'choice') {
      const checked = form.querySelector(`input[name="${q.id}"]:checked`);
      if (!checked) {
        if (q.required) {
          card?.classList.add('is-invalid');
          firstInvalidCard ??= card;
        }
        continue;
      }
      answers[q.id] = checked.value;
    } else {
      const textarea = form.elements[q.id];
      const text = textarea ? textarea.value.trim() : '';
      if (text) answers[q.id] = text;
    }
  }

  return { answers, firstInvalidCard };
}

function render(data) {
  questionsData = data.questions || [];
  hasSubmittedBefore = Boolean(data.submitted);
  insightsLink.hidden = !data.can_view_insights;

  renderStatusBanner(data.submitted, data.updated_at);
  questionList.replaceChildren(
    ...questionsData.map((q) => buildQuestionField(q, data.answers?.[q.id])),
  );

  stateBox.hidden = true;
  feedbackContent.hidden = false;
}

async function load() {
  showState('Carregando formulário de feedback...');
  try {
    render(await fetchMyFeedback());
  } catch (error) {
    if (error.status === 401) return;
    showState(error.message, { error: true, onRetry: load });
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  showSubmitNotice('');

  const { answers, firstInvalidCard } = collectAnswers();
  if (firstInvalidCard) {
    showSubmitNotice('Responda a todas as perguntas obrigatórias destacadas acima.', 'error');
    firstInvalidCard.scrollIntoView({ behavior: 'smooth', block: 'center' });
    return;
  }

  submitButton.disabled = true;
  submitButton.textContent = hasSubmittedBefore ? 'Atualizando...' : 'Enviando...';

  try {
    const result = await saveMyFeedback(answers);
    hasSubmittedBefore = true;
    renderStatusBanner(true, result.updated_at);
    showSubmitNotice(
      result.updated ? 'Suas respostas foram atualizadas!' : 'Feedback enviado com sucesso! Obrigado por testar o Alume.',
      'success',
    );
  } catch (error) {
    if (error.status === 401) return;
    showSubmitNotice(error.message, 'error');
    submitButton.textContent = hasSubmittedBefore ? 'Atualizar feedback' : 'Enviar feedback';
  } finally {
    submitButton.disabled = false;
  }
});

load();
