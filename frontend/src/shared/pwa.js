/** Registra o Service Worker para habilitar a instalação e comportamento de PWA. */
export function registerPwa() {
  if (!('serviceWorker' in navigator)) return;

  const register = () => {
    const swUrl = new URL('../../sw.js', import.meta.url);
    navigator.serviceWorker.register(swUrl.href, { scope: '/' }).catch(() => {
      // Falha silenciosa em ambientes sem suporte ou contexto não seguro.
    });
  };

  if (document.readyState === 'complete') {
    register();
  } else {
    window.addEventListener('load', register, { once: true });
  }
}
