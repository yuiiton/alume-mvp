import { logout } from '../features/auth/auth-api.js';
import { redirectToLogin, routes } from './auth-state.js';
import { el } from './dom.js';
import { registerPwa } from './pwa.js';

const ITEMS = [
  { key: 'dashboard', label: 'Dashboard', shortLabel: 'Início', icon: 'bi-grid-1x2', href: routes.dashboard },
  { key: 'agenda', label: 'Minha agenda', shortLabel: 'Agenda', icon: 'bi-calendar3', href: routes.agenda },
  { key: 'simulator', label: 'Simulador de faltas', shortLabel: 'Simulador', icon: 'bi-calculator', href: routes.simulator() },
  { key: 'assistant', label: 'Assistente', shortLabel: 'Assistente', icon: 'bi-chat-dots', href: routes.assistant },
  { key: 'feedback', label: 'Feedback', shortLabel: 'Feedback', icon: 'bi-chat-square-heart', href: routes.feedback },
];

function showMessage(message) {
  const toast = el('div', { class: 'toast-msg', text: message, attrs: { role: 'alert' } });
  document.body.append(toast);
  setTimeout(() => toast.remove(), 5000);
}

async function handleLogout(button) {
  button.disabled = true;
  try {
    await logout();
    redirectToLogin();
  } catch (error) {
    if (error.status === 401) return; // já foi redirecionado para o login
    button.disabled = false;
    showMessage(error.message);
  }
}

/**
 * Monta a navegação lateral (barra inferior em telas pequenas) e o botão de encerrar sessão.
 * @param {HTMLElement} container elemento <aside> que receberá a navegação
 * @param {string} activeKey chave do item da tela atual
 */
export function renderNavbar(container, activeKey) {
  registerPwa();
  container.setAttribute('aria-label', 'Navegação principal');

  const brand = el('a', { class: 'brand', attrs: { href: routes.dashboard } }, [
    el('span', { class: 'brand-icon' }, [el('i', { class: 'bi bi-mortarboard-fill' })]),
    'alume',
  ]);

  const nav = el('nav', {}, [el('div', { class: 'nav-title', text: 'Menu' })]);

  for (const item of ITEMS) {
    const icon = el('i', { class: `bi ${item.icon}`, attrs: { 'aria-hidden': 'true' } });
    const fullLabel = el('span', { class: 'nav-label-full', text: item.label });
    const shortLabel = el('span', { class: 'nav-label-short', text: item.shortLabel ?? item.label });

    if (!item.href) {
      nav.append(
        el('span', { class: 'nav-link is-soon', attrs: { 'aria-disabled': 'true', title: 'Em breve' } }, [
          icon,
          fullLabel,
          shortLabel,
          el('span', { class: 'visually-hidden', text: ' (em breve)' }),
        ]),
      );
      continue;
    }

    const attrs = { href: item.href };
    if (item.key === activeKey) attrs['aria-current'] = 'page';
    nav.append(
      el('a', { class: `nav-link${item.key === activeKey ? ' active' : ''}`, attrs }, [
        icon,
        fullLabel,
        shortLabel,
      ]),
    );
  }

  const logoutButton = el(
    'button',
    { class: 'nav-link nav-logout', attrs: { type: 'button' } },
    [
      el('i', { class: 'bi bi-box-arrow-right', attrs: { 'aria-hidden': 'true' } }),
      el('span', { class: 'nav-label-full', text: 'Sair' }),
      el('span', { class: 'nav-label-short', text: 'Sair' }),
    ],
  );
  logoutButton.addEventListener('click', () => handleLogout(logoutButton));
  nav.append(logoutButton);

  container.replaceChildren(brand, nav);
}
