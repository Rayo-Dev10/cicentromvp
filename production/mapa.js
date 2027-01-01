/* Un primer clic de puntero por documento. La página, la lista de zonas y la
   firma semanal son idénticas para todas las visitas a la misma versión. */
(() => {
  'use strict';
  const ticket = document.currentScript?.dataset.mapa;
  if (!ticket || window !== window.top) return;
  const blocked = () => {
    if (navigator.globalPrivacyControl || navigator.doNotTrack === '1' ||
        window.doNotTrack === '1' || location.search) return true;
    try {
      const prior = JSON.parse(localStorage.getItem('ci-medicion'));
      return prior?.eleccion === 'no' && (!Number.isInteger(prior.hasta) ||
          prior.hasta > Math.floor(Date.now() / 86400000));
    } catch { return true; }
  };
  if (blocked()) return;
  const [, , route, zones] = JSON.parse(atob(ticket.split('.')[0]));
  if (route !== location.pathname) return;
  const exclude = [
    'form', 'input', 'textarea', 'select', 'option', 'label', 'output', '[form]', '[contenteditable]',
    '[role="form"]', '[role="textbox"]', 'dialog', '[role="dialog"]', '[data-no-track]',
    '#ci-medicion', '#ci-preferencia', '[hidden]', '[inert]', '[aria-hidden="true"]',
    'a[href*="/pqr"]', 'a[href*="/ingresar"]', 'a[href*="/pulso"]', 'a[href*="//pulso."]',
    'a[href*="/admin"]', 'a[href*="/cuenta"]', '[data-track="s-pqr-band"]', '[data-track="calculadora-precios"]'
  ].join(',');
  const stop = () => document.removeEventListener('click', sample, true);
  function sample(event) {
    if (!event.isTrusted || event.button !== 0 || event.detail < 1 || document.hidden) return;
    if (blocked() || location.pathname !== route) return stop();
    if (!(event.target instanceof Element) || event.target.closest(exclude)) return;
    const zone = event.target.closest('[data-track]');
    if (!zone) return;
    const index = zones.indexOf(zone.dataset.track);
    if (index < 0) return;
    const rect = zone.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const col = Math.floor(8 * (event.clientX - rect.left) / rect.width);
    const row = Math.floor(4 * (event.clientY - rect.top) / rect.height);
    if (col < 0 || col > 7 || row < 0 || row > 3) return;
    stop();
    const body = JSON.stringify([ticket, index, innerWidth < 768 ? 'm' : 'a', row * 8 + col]);
    fetch('/api/mapa', {
      method: 'POST', keepalive: true, credentials: 'omit', referrerPolicy: 'no-referrer',
      redirect: 'error', headers: {'Content-Type': 'application/json', 'X-CI-Mapa': '1'}, body
    }).catch(() => {});
  }
  document.addEventListener('click', sample, {capture: true, passive: true});
})();
