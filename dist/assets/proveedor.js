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
  const web = sheet.querySelector('.sup-offer a.btn[href]');
  const baseWeb = web?.getAttribute('href');
  // El sector procede del enlace ya validado por la navegación del sitio.
  const sector = web ? new URL(web.href).searchParams.get('sector') : null;
  const warning = sheet.querySelector('[data-sup-warning]');
  const scope = sheet.querySelector('[data-sup-scope]');
  const choices = filter.querySelector('.sup-options');
  const toggle = filter.querySelector('.sup-toggle');
  const compact = matchMedia('(max-width:720px)');
  const combined = document.createElement('a');
  combined.className = 'line';
  combined.hidden = true;
  if (quote && offer) filter.querySelector('.sup-feedback')?.append(combined);
  let selection = '', stale=false;

  function expand(open){
    if(!toggle)return;
    toggle.hidden=!compact.matches;
    choices.hidden=compact.matches&&!open;
    toggle.setAttribute('aria-expanded',String(!choices.hidden));
    toggle.textContent=choices.hidden?'Elegir líneas':'Ocultar opciones';
  }
  toggle?.addEventListener('click',()=>expand(choices.hidden));
  compact.addEventListener('change',()=>expand(!selection));

  function updateQuote(active, names) {
    // No reconstruir un destino eliminado por el CMS.
    const multiple=active.length>1;
    const single=active.length===1
      ? document.getElementById(active[0].getAttribute('aria-controls'))?.querySelector('.actions a.btn[href]')
      : null;
    if(web){
      let destination=single?.getAttribute('href')||baseWeb;
      if(multiple){
        const target=new URL(baseWeb,document.baseURI);
        target.searchParams.set('lineas',selection);
        destination=target.pathname+target.search.replace(/%2C/gi,',')+target.hash;
      }
      web.setAttribute('href',destination);
      web.textContent=multiple?'Cotizar las '+active.length+' líneas':'Cotizar en línea';
    }
    if(!quote)return;
    const target=multiple?(web||offer):single;
    quote.setAttribute('href', target?.getAttribute('href') || originalQuote);
    if (target) {
      const channel = target.protocol === 'mailto:' ? ' por correo' : '';
      quote.setAttribute('aria-label', 'Cotizar ' + names.join(', ') + channel);
    } else quote.removeAttribute('aria-label');
    combined.hidden = !multiple || !target;
    if (multiple && target) {
      combined.setAttribute('href',target.getAttribute('href'));
      combined.textContent = 'Cotizar ' + active.length + ' líneas'+(web?' en una solicitud':' por correo');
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
    if(scope)scope.textContent=count>3?count+' líneas seleccionadas':title.textContent;
    if(warning){
      warning.hidden=!stale;
      warning.textContent=stale?'Este enlace incluye líneas que ya no están disponibles. '+(count?'Solo se muestran las disponibles.':'Se muestra la ficha global.')+' Confirma tu selección antes de cotizar o imprimir.':'';
    }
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
    stale=[...requested].some(name=>name&&!options.some(option=>option.value===name));
    render();
    expand(stale||!selection);
  }

  function update() {
    stale=false;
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
    if (!selection&&!stale) return;
    for (const option of options) option.checked = false;
    update();
  });
  if (jump) jump.addEventListener('click', () => {
    const heading = sheet.querySelector('.sup-line:not([hidden]) h2');
    if (!heading) return;
    expand(false);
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
    const shared=new URL(location.pathname,location.origin);
    if (value) shared.searchParams.set('lineas',value);
    if (sector) shared.searchParams.set('sector',sector);
    const url=shared.href.replace(/%2C/gi,',');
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
