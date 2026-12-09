import { redirectToDashboard } from '../../shared/auth-state.js';
import { registerPwa } from '../../shared/pwa.js';
import { login } from './auth-api.js';

registerPwa();

const form = document.getElementById('loginForm');
const usernameInput = document.getElementById('login');
const passwordInput = document.getElementById('password');
const submitButton = document.getElementById('submitButton');
const notice = document.getElementById('notice');

function showNotice(message, type) {
  notice.textContent = message;
  notice.classList.remove('notice--success', 'notice--error');
  if (type) {
    notice.classList.add(`notice--${type}`);
  }
}

if (new URLSearchParams(window.location.search).get('expired') === '1') {
  showNotice('Sua sessão expirou. Faça login novamente.', 'error');
  window.history.replaceState({}, document.title, window.location.pathname);
}

function setLoading(isLoading) {
  submitButton.disabled = isLoading;
  usernameInput.disabled = isLoading;
  passwordInput.disabled = isLoading;
  submitButton.textContent = isLoading ? 'ENTRANDO...' : 'ENTRAR';
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  showNotice('', null);
  setLoading(true);
  let redirecting = false;

  try {
    await login(usernameInput.value.trim(), passwordInput.value);
    showNotice('Login realizado com sucesso.', 'success');
    redirecting = true;
    redirectToDashboard();
  } catch (error) {
    showNotice(error.message, 'error');
  } finally {
    // A senha não deve permanecer no formulário depois da tentativa.
    passwordInput.value = '';
    // Em caso de sucesso, mantém o formulário travado enquanto a próxima tela carrega.
    if (!redirecting) setLoading(false);
  }
});
