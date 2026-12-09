import { el } from '../../shared/dom.js';
import { renderMarkdown } from '../../shared/markdown.js';
import { renderNavbar } from '../../shared/navbar.js';
import {
  deleteApiKey,
  fetchApiKeyStatus,
  saveApiKey,
  sendChatMessage,
} from './assistant-api.js';

const apiKeyModal = document.getElementById('apiKeyModal');
const openApiKeyModalButton = document.getElementById('openApiKeyModalButton');
const closeApiKeyModalButton = document.getElementById('closeApiKeyModalButton');
const gearAlertDot = document.getElementById('gearAlertDot');
const subtitle = document.getElementById('apiKeySubtitle');
const badge = document.getElementById('apiKeyBadge');
const form = document.getElementById('apiKeyForm');
const input = document.getElementById('apiKeyInput');
const saveButton = document.getElementById('saveKeyButton');
const deleteButton = document.getElementById('deleteKeyButton');
const notice = document.getElementById('apiKeyNotice');

const statusDot = document.getElementById('assistantStatusDot');
const statusText = document.getElementById('assistantStatusText');
const clearChatButton = document.getElementById('clearChatButton');
const conversation = document.getElementById('conversation');
const chatErrorScreen = document.getElementById('chatErrorScreen');
const chatErrorMessage = document.getElementById('chatErrorMessage');
const retryChatButton = document.getElementById('retryChatButton');
const backToChatButton = document.getElementById('backToChatButton');
const suggestionArea = document.getElementById('suggestionArea');
const chatForm = document.getElementById('chatForm');
const chatInput = document.getElementById('chatInput');
const sendChatButton = document.getElementById('sendChatButton');
const suggestionButtons = Array.from(document.querySelectorAll('.suggestion'));

const dateFormat = new Intl.DateTimeFormat('pt-BR', {
  day: '2-digit',
  month: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
});

let hasApiKey = false;
let isSendingChat = false;
let chatHistory = [];
let lastFailedQuestion = null;

renderNavbar(document.getElementById('navbar'), 'assistant');

function showNotice(message, type = null) {
  notice.textContent = message;
  notice.classList.remove('notice--success', 'notice--error');
  if (type) notice.classList.add(`notice--${type}`);
}

function setBusy(busy) {
  input.disabled = busy;
  saveButton.disabled = busy;
  deleteButton.disabled = busy;
}

function updateChatControls() {
  const enabled = hasApiKey && !isSendingChat;
  chatInput.disabled = !enabled;
  sendChatButton.disabled = !enabled;
  for (const btn of suggestionButtons) {
    btn.disabled = !enabled;
  }

  statusDot.classList.toggle('is-offline', !hasApiKey);
  gearAlertDot.hidden = hasApiKey;
  if (!hasApiKey) {
    statusText.textContent = 'Chave de API não configurada (clique na engrenagem)';
    chatInput.placeholder = 'Configure sua chave de API na engrenagem acima para habilitar o chat';
  } else if (isSendingChat) {
    statusText.textContent = 'Consultando seus dados e gerando resposta...';
  } else {
    statusText.textContent = 'Disponível para ajudar';
    chatInput.placeholder = 'Pergunte sobre sua frequência, faltas restantes, aulas ou simulações...';
  }

  clearChatButton.hidden = chatHistory.length === 0 || isSendingChat;
}

function createMessageElement(role, text, { error = false, loading = false, markdown = false } = {}) {
  const iconClass = role === 'user' ? 'bi-person-fill' : 'bi-stars';
  const bubbleClasses = ['message-bubble'];
  if (error) bubbleClasses.push('is-error');
  if (loading) bubbleClasses.push('is-loading');

  let bubble;
  if (loading) {
    bubble = el(
      'div',
      {
        class: bubbleClasses.join(' '),
        attrs: { 'aria-label': 'Consultando seus dados e gerando resposta' },
      },
      [
        el('span', { class: 'typing-dots', attrs: { 'aria-hidden': 'true' } }, [
          el('span'),
          el('span'),
          el('span'),
        ]),
      ],
    );
  } else if (markdown) {
    bubble = el('div', { class: `${bubbleClasses.join(' ')} md-content` });
    bubble.append(renderMarkdown(text));
  } else {
    bubble = el('div', { class: bubbleClasses.join(' '), text });
  }

  return el('article', { class: `message ${role}` }, [
    el('div', { class: 'message-avatar', attrs: { 'aria-hidden': 'true' } }, [
      el('i', { class: `bi ${iconClass}` }),
    ]),
    bubble,
  ]);
}

function renderWelcomeMessage() {
  if (conversation.children.length > 0) return;
  const welcome = hasApiKey
    ? 'Olá! Sou o Assistente do Alume. Pergunte sobre sua frequência, margem de faltas, alertas, próximas aulas ou simule ausências.'
    : 'Olá! Para começar a conversar comigo sobre seus dados de frequência, clique no botão de engrenagem no canto superior direito do chat para cadastrar sua chave de API do Gemini.';
  conversation.append(createMessageElement('assistant', welcome));
}

function appendMessage(role, text, options = {}) {
  const node = createMessageElement(role, text, options);
  conversation.append(node);
  conversation.scrollTop = conversation.scrollHeight;
  return node;
}

function renderStatus(status) {
  badge.hidden = false;
  hasApiKey = Boolean(status.configured);

  if (status.configured) {
    badge.dataset.risk = 'estavel';
    badge.textContent = 'Configurada';
    const updatedText = status.updated_at ? ` · atualizada em ${dateFormat.format(new Date(status.updated_at))}` : '';
    subtitle.textContent = `Chave ativa: ${status.masked_key ?? 'configurada'}${updatedText}`;
    saveButton.textContent = 'Atualizar chave';
    deleteButton.hidden = false;
  } else {
    badge.dataset.risk = 'em_risco';
    badge.textContent = 'Não configurada';
    subtitle.textContent = 'Nenhuma chave cadastrada para sua matrícula.';
    saveButton.textContent = 'Salvar chave';
    deleteButton.hidden = true;
  }

  if (chatHistory.length === 0) {
    conversation.replaceChildren();
    renderWelcomeMessage();
  }
  updateChatControls();
}

function showChatErrorScreen(message, failedQuestion) {
  lastFailedQuestion = failedQuestion;
  chatErrorMessage.textContent = message;
  chatErrorScreen.hidden = false;
  conversation.hidden = true;
  suggestionArea.hidden = true;
  chatForm.hidden = true;
}

function hideChatErrorScreen() {
  chatErrorScreen.hidden = true;
  conversation.hidden = false;
  suggestionArea.hidden = false;
  chatForm.hidden = false;
}

const MAX_HISTORY_CONTENT_LENGTH = 6000;

function trimHistoryText(value) {
  const clean = String(value ?? '').trim();
  if (clean.length <= MAX_HISTORY_CONTENT_LENGTH) return clean;
  return `${clean.slice(0, MAX_HISTORY_CONTENT_LENGTH - 3)}...`;
}

async function submitChatMessage(rawText, { reuseUserBubble = false } = {}) {
  const text = rawText.trim();
  if (!text || !hasApiKey || isSendingChat) return;

  hideChatErrorScreen();

  if (chatHistory.length === 0 && !reuseUserBubble) {
    conversation.replaceChildren();
  }

  const historySnapshot = chatHistory.slice(-20);
  const userNode = reuseUserBubble ? null : appendMessage('user', text);
  if (!reuseUserBubble) chatInput.value = '';

  isSendingChat = true;
  updateChatControls();
  const thinkingNode = appendMessage('assistant', '', { loading: true });

  try {
    const response = await sendChatMessage(text, historySnapshot);
    thinkingNode.remove();
    appendMessage('assistant', response.reply, { markdown: true });
    chatHistory = [
      ...historySnapshot,
      { role: 'user', content: trimHistoryText(text) },
      { role: 'assistant', content: trimHistoryText(response.reply) },
    ].slice(-20);
  } catch (error) {
    if (error.status === 401) return;
    thinkingNode.remove();
    if (userNode) userNode.remove();
    if (chatHistory.length === 0) renderWelcomeMessage();
    showChatErrorScreen(error.message, text);
  } finally {
    isSendingChat = false;
    updateChatControls();
    if (!chatForm.hidden) chatInput.focus();
  }
}

async function loadStatus() {
  try {
    renderStatus(await fetchApiKeyStatus());
  } catch (error) {
    if (error.status === 401) return;
    badge.hidden = true;
    hasApiKey = false;
    subtitle.textContent = 'Não foi possível verificar o status da chave.';
    showNotice(error.message, 'error');
    renderWelcomeMessage();
    updateChatControls();
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  showNotice('');

  const key = input.value.trim();
  if (key.length < 20 || /\s/.test(key)) {
    showNotice('Informe uma chave de API do Gemini válida (mínimo de 20 caracteres, sem espaços).', 'error');
    return;
  }

  setBusy(true);
  try {
    const status = await saveApiKey(key);
    input.value = '';
    renderStatus(status);
    showNotice('Chave de API salva com segurança.', 'success');
  } catch (error) {
    if (error.status === 401) return;
    showNotice(error.message, 'error');
  } finally {
    input.value = '';
    setBusy(false);
  }
});

deleteButton.addEventListener('click', async () => {
  showNotice('');
  setBusy(true);
  try {
    await deleteApiKey();
    renderStatus({ configured: false });
    showNotice('Chave de API removida.', 'success');
  } catch (error) {
    if (error.status === 401) return;
    showNotice(error.message, 'error');
  } finally {
    setBusy(false);
  }
});

chatForm.addEventListener('submit', (event) => {
  event.preventDefault();
  submitChatMessage(chatInput.value);
});

for (const button of suggestionButtons) {
  button.addEventListener('click', () => {
    submitChatMessage(button.dataset.question || '');
  });
}

clearChatButton.addEventListener('click', () => {
  chatHistory = [];
  hideChatErrorScreen();
  conversation.replaceChildren();
  renderWelcomeMessage();
  updateChatControls();
});

retryChatButton.addEventListener('click', () => {
  if (!lastFailedQuestion) {
    hideChatErrorScreen();
    return;
  }
  const question = lastFailedQuestion;
  lastFailedQuestion = null;
  submitChatMessage(question);
});

backToChatButton.addEventListener('click', () => {
  hideChatErrorScreen();
  chatInput.focus();
});

function openModal() {
  showNotice('');
  if (typeof apiKeyModal.showModal === 'function') {
    apiKeyModal.showModal();
  } else {
    apiKeyModal.setAttribute('open', '');
  }
  input.focus();
}

function closeModal() {
  if (typeof apiKeyModal.close === 'function') {
    apiKeyModal.close();
  } else {
    apiKeyModal.removeAttribute('open');
  }
}

openApiKeyModalButton.addEventListener('click', openModal);
closeApiKeyModalButton.addEventListener('click', closeModal);
apiKeyModal.addEventListener('click', (event) => {
  if (event.target === apiKeyModal) closeModal();
});

loadStatus();
