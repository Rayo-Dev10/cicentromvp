// La ficha completa se entrega en HTML. Solo el selector y sus acciones requieren JS.
(() => {
  'use strict';
  const sheet = document.querySelector('[data-supplier]');
  if (!sheet) return;
  const filter = sheet.querySelector('.sup-filter');
  const reset = sheet.querySelector('[data-sup-reset]');
  const status = sheet.querySelector('[data-sup-status]');
  const title = sheet.querySelector('[data-sup-title]');
  const options = [...sheet.querySelectorAll('.sup-options input[type="checkbox"]')];
  if (!filter || !reset || !status || !title || !options.length) return;

  const allTitle = title.textContent;
  const pageTitle = document.title;
  const jump = filter.querySelector('[data-sup-jump]');
  const rules = [...sheet.querySelectorAll('[data-sup-lines]')].map(node => ({
    node, lines: node.dataset.supLines.split(/[\s,]+/)
  }));
  const mail = [...sheet.querySelectorAll('a[data-sup-mail][href^="mailto:"]')].map(link => ({
    link, base: link.getAttribute('href')
  }));
  const share = sheet.querySelector('[data-share]');
  const feedback = sheet.querySelector('.printbar [role="status"]');
  const print = sheet.querySelector('[data-print]');
  const quote = document.querySelector('.userlinks a.navbtn[href]');
  const originalQuote = quote?.getAttribute('href');
  const offer = sheet.querySelector('.sup-offer a[data-sup-mail][href^="mailto:"]');
  const combined = document.createElement('a');
  combined.className = 'line';
  combined.hidden = true;
  if (quote && offer) filter.querySelector('.sup-feedback')?.append(combined);
  let selection = '';

  function updateQuote(active, names) {
    // Reutilizar los destinos autorizados por el CMS, incluso en copias sin formulario.
    if (!quote) return;
    const single = active.length === 1
      ? document.getElementById(active[0].getAttribute('aria-controls'))?.querySelector('.actions a.btn[href]')
      : null;
    const multiple = active.length > 1 && Boolean(offer);
    const target = multiple ? offer : single;
    quote.setAttribute('href', target?.getAttribute('href') || originalQuote);
    if (target) {
      const channel = target.protocol === 'mailto:' ? ' por correo' : '';
      quote.setAttribute('aria-label', 'Cotizar ' + names.join(', ') + channel);
    } else quote.removeAttribute('aria-label');
    combined.hidden = !multiple;
    if (multiple) {
      combined.href = offer.href;
      combined.textContent = 'Cotizar ' + active.length + ' líneas por correo';
    } else combined.removeAttribute('href');
  }

  // Los identificadores y nombres publicados siempre proceden de los controles locales.
  function render() {
    const active = options.filter(option => option.checked);
    const ids = new Set(active.map(option => option.value));
    const names = active.map(option => option.labels[0].textContent.trim());
    const count = active.length;
    selection = [...ids].join(',');
    for (const {node, lines} of rules) {
      node.hidden = count
        ? !lines.some(line => line === 'selected' || ids.has(line))
        : lines.includes('selected');
    }
    for (const option of options) option.labels[0].classList.toggle('is-checked', option.checked);
    reset.setAttribute('aria-pressed', String(!count));
    title.textContent = count ? names.join(' · ') : allTitle;
    document.title = count ? 'Ficha de proveedor · ' + names.join(' · ') + ' | C.I. Centro' : pageTitle;
    const visible = count || options.length;
    status.textContent = visible === 1 ? 'Se muestra 1 línea.'
      : 'Se muestran ' + (count ? '' : 'las ') + visible + ' líneas.';
    if (feedback) feedback.textContent = '';
    for (const {link, base} of mail) {
      if (!count) { link.setAttribute('href', base); continue; }
      const url = new URL(base);
      const body = url.searchParams.get('body') || '';
      const context = count === 1 ? 'Línea de interés' : 'Líneas de interés';
      url.searchParams.set('body', body + (body ? '\r\n\r\n' : '') + context + ': ' + names.join(', ') + '.');
      url.search = url.searchParams.toString().replace(/\+/g, '%20');
      link.href = url.href;
    }
    updateQuote(active, names);
  }

  function restore() {
    const params = new URLSearchParams(location.search);
    const values = [...params.getAll('lineas'), ...params.getAll('linea')];
    const requested = new Set(values.join(',').split(',').map(item => item.trim().toLowerCase()));
    for (const option of options) option.checked = requested.has(option.value);
    render();
  }

  function update() {
    render();
    if (location.protocol === 'file:') return;
    const url = new URL(location.href);
    url.searchParams.delete('linea');
    url.searchParams.delete('lineas');
    // Preservar parámetros ajenos sin incluirlos en el enlace compartido.
    if (selection) url.search += (url.search ? '&' : '?') + 'lineas=' + selection;
    if (url.hash.startsWith('#linea-')) url.hash = '';
    if (url.href !== location.href) {
      try { history.pushState(null, '', url); }
      catch { /* Un visor restringido aún permite filtrar e imprimir la selección. */ }
    }
  }

  filter.addEventListener('change', event => {
    if (options.includes(event.target)) update();
  });
  reset.addEventListener('click', () => {
    if (!selection) return;
    for (const option of options) option.checked = false;
    update();
  });
  if (jump) jump.addEventListener('click', () => {
    const heading = sheet.querySelector('.sup-line:not([hidden]) h2');
    if (!heading) return;
    heading.tabIndex = -1;
    heading.focus({preventScroll:true});
    heading.scrollIntoView({block:'start'});
  });
  window.addEventListener('popstate', restore);
  window.addEventListener('pageshow', event => { if (event.persisted) restore(); });

  // site.js comparte la ruta básica de las demás páginas. Aquí la selección forma parte de la ficha.
  if (share && feedback) share.onclick = async () => {
    if (location.protocol === 'file:') {
      feedback.textContent = 'Guarda esta copia local en PDF para compartirla.';
      return;
    }
    const value = selection;
    const url = location.origin + location.pathname + (value ? '?lineas=' + value : '');
    try {
      await navigator.clipboard.writeText(url);
      if (value === selection) feedback.textContent = 'Enlace copiado.';
    } catch {
      if (value === selection) feedback.textContent = url;
    }
  };
  if (print) print.onclick = () => window.print();

  // Solo abrir las preguntas visibles durante la impresión. Respetar el estado previo al regresar.
  const openedForPrint = new Set();
  window.addEventListener('beforeprint', () => {
    for (const detail of sheet.querySelectorAll('.sup-line details:not([open])')) {
      if (!detail.closest('[hidden]')) {
        openedForPrint.add(detail);
        detail.open = true;
      }
    }
  });
  window.addEventListener('afterprint', () => {
    for (const detail of openedForPrint) detail.open = false;
    openedForPrint.clear();
  });
  restore();
  filter.hidden = false;
  sheet.classList.add('sup-enhanced');
})();
