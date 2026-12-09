/** Registra o Service Worker para habilitar a instalação e comportamento de PWA. */
export function registerPwa() {
  if (!('serviceWorker' in navigator)) return;
  window.addEventListener('load', () => {
    const swUrl = new URL('../../sw.js', import.meta.url);
    navigator.serviceWorker.register(swUrl.href, { scope: '/' }).catch(() => {
      // Falha silenciosa em ambientes sem suporte ou contexto não seguro.
    });
  });
}
