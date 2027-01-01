/* Un solo resumen por página autorizada. No se lee el contenido de los controles. */
(() => {
  'use strict';
  const ticket = document.currentScript?.dataset.ticket;
  const notice = document.currentScript?.dataset.notice;
  const dialog = document.getElementById('ci-medicion');
  const preference = document.getElementById('ci-preferencia');
  const restricted = () => navigator.globalPrivacyControl || navigator.doNotTrack === '1';
  if (!ticket || !dialog || !preference || restricted() || !window.IntersectionObserver) return;
  const [, expires, , path, , allowed] = JSON.parse(atob(ticket.split('.')[0]));
  if (path !== location.pathname || expires * 1000 < Date.now() || window !== window.top) return;
  const key = 'ci-medicion';
  const today = () => Math.floor(Date.now() / 86400000);
  let until = 0;
  function readChoice() {
    try {
      const raw = localStorage.getItem(key);
      if (!raw) return '';
      const record = JSON.parse(raw);
      if (record?.aviso === notice && Number.isInteger(record.hasta) &&
          record.hasta > today() && record.hasta <= today() + 180) {
        until = record.hasta;
        return record.eleccion;
      }
      localStorage.removeItem(key);
    } catch { /* La preferencia se conserva en memoria si no hay almacenamiento local. */ }
    return '';
  }
  const excluded = 'form,input,textarea,select,option,[contenteditable],dialog,[role="dialog"],[data-no-track],#ci-medicion,#ci-preferencia';
  const nodes = Array.from(document.querySelectorAll('[data-track]')).filter(el =>
    allowed.includes(el.dataset.track) && !el.closest(excluded));
  if (!nodes.length) return;
  const viewport = innerWidth < 640 ? 'm' : innerWidth < 1024 ? 't' : innerWidth < 1440 ? 'd' : 'w';
  let choice = readChoice(), batch = null, submitted = false;

  function begin() {
    if (batch || submitted || restricted() || until <= today() || document.hidden || choice !== 'si') return;
    const zones = new Map();
    let last = performance.now(), activeUntil = last + 30000, active = 0, depth = 0, clicks = 0;
    const events = new AbortController();
    const on = (el, evt, fn) => el.addEventListener(evt, fn, {capture: true, passive: true, signal: events.signal});
    for (const el of nodes) {
      zones.set(el, {seen: 0, acted: 0, mouse: 0, touch: 0, keyboard: 0, repeat: 0,
        near: [], points: new Map(), since: null, time: 0});
    }

    function advance(now = performance.now()) {
      const end = Math.min(now, activeUntil);
      active += Math.max(0, end - last);
      for (const z of zones.values()) {
        if (z.since === null) continue;
        if (now - z.since >= 1000) z.seen = 1;
        z.time += Math.max(0, end - Math.max(last, z.since));
      }
      last = now;
    }

    // Una zona alta puede llenar la pantalla sin caber completa en ella.
    function read() {
      const now = performance.now();
      advance(now);
      const height = Math.max(1, document.documentElement.scrollHeight);
      const bottom = Math.max(0, window.scrollY + innerHeight);
      depth = Math.max(depth, Math.min(100, Math.floor((bottom + 1) * 100 / height)));
      for (const [el, z] of zones) {
        const r = el.getBoundingClientRect();
        const y = Math.min(innerHeight, r.bottom) - Math.max(0, r.top);
        const x = Math.min(innerWidth, r.right) - Math.max(0, r.left);
        const visible = x > 0 && y > 0 && x * y >= 0.5 * Math.min(r.width, innerWidth) * Math.min(r.height, innerHeight)
          && !el.closest('[hidden],[aria-hidden="true"],[inert]') && getComputedStyle(el).visibility === 'visible';
        z.since = visible ? z.since ?? now : null;
      }
    }
    let raf = 0;
    const schedule = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; read(); }); };
    const observer = new IntersectionObserver(schedule, {threshold: [0, .5, 1]});
    for (const el of nodes) observer.observe(el);
    read();
    on(window, 'resize', schedule);
    on(window, 'scroll', schedule);
    for (const event of ['pointerdown', 'keydown', 'scroll']) {
      on(document, event, e => {
        if (!e.isTrusted || e.target.closest?.(excluded)) return;
        advance();
        activeUntil = last + 30000;
      });
    }
    on(document, 'click', e => {
      if (!e.isTrusted || !(e.target instanceof Element) || e.target.closest(excluded) || clicks >= 128) return;
      const el = e.target.closest('[data-track]');
      const z = zones.get(el);
      if (!z) return;
      advance();
      if (e.detail === 0) {
        z.keyboard++;
      } else {
        const r = el.getBoundingClientRect();
        if (!r.width || !r.height) return;
        const col = Math.min(23, Math.max(0, Math.floor(24 * (e.clientX - r.left) / r.width)));
        const row = Math.min(11, Math.max(0, Math.floor(12 * (e.clientY - r.top) / r.height)));
        const cell = row * 24 + col;
        if (z.points.size >= 64 && !z.points.has(cell)) return;
        z.points.set(cell, (z.points.get(cell) || 0) + 1);
        if (e.pointerType === 'touch' || e.sourceCapabilities?.firesTouchEvents) z.touch++;
        else z.mouse++;
        z.near = z.near.filter(t => last - t <= 2000);
        z.near.push(last);
        if (z.near.length === 3) { z.repeat++; z.near = []; }
      }
      clicks++;
      if (z.seen) z.acted = 1;
    });

    batch = send => {
      advance();
      events.abort();
      observer.disconnect();
      cancelAnimationFrame(raf);
      batch = null;
      if (!send || until <= today() || choice !== 'si' || restricted() || Date.now() >= expires * 1000) return;
      submitted = true;
      const seconds = Math.min(3600, Math.floor(active / 1000));
      const summary = {permiso: true, ticket, ancho: viewport, activo: seconds, lectura: depth, zonas: {}};
      for (const [el, z] of zones) {
        if (z.seen || z.mouse || z.touch || z.keyboard) {
          summary.zonas[el.dataset.track] = [z.seen, z.acted, z.mouse, z.touch, z.keyboard, z.repeat,
            Math.min(seconds, Math.floor(z.time / 1000)), [...z.points]];
        }
      }
      fetch('/api/analitica', {method: 'POST', credentials: 'omit', keepalive: true,
        referrerPolicy: 'no-referrer', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(summary)}).catch(() => {});
    };
  }

  function apply(next, save = false) {
    choice = next === 'si' || next === 'no' ? next : '';
    if (save) {
      until = today() + 180;
      try { localStorage.setItem(key, JSON.stringify({aviso: notice, hasta: until, eleccion: choice})); }
      catch { try { localStorage.removeItem(key); } catch {} }
    }
    if (choice !== 'si') batch?.(false);
    dialog.hidden = Boolean(choice);
    preference.hidden = !choice;
    preference.textContent = 'Preferencias de medición' +
      (choice === 'si' ? ' · Aceptada' : choice === 'no' ? ' · Rechazada' : '');
    if (choice === 'si') begin();
  }
  dialog.addEventListener('click', e => {
    if (e.target.matches('button[value]')) apply(e.target.value, true);
  });
  preference.addEventListener('click', () => {
    dialog.hidden = false;
    dialog.querySelector('button').focus({preventScroll: true});
  });
  dialog.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      if (!choice) apply('no', true);
      else dialog.hidden = true;
    }
  });
  window.addEventListener('storage', e => {
    if (e.key === key || e.key === null) apply(readChoice());
  });
  document.addEventListener('visibilitychange', () => document.hidden ? batch?.(true) : begin());
  window.addEventListener('pagehide', () => batch?.(true));
  window.addEventListener('pageshow', e => {
    if (e.persisted) apply(readChoice());
  });
  apply(choice);
})();
