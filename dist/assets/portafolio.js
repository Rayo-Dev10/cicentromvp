(() => {
  'use strict';
  const tabs = document.querySelector('.pf-tabs');
  if (tabs) {
    const groups = [...tabs.querySelectorAll('[data-topic]')];
    const cards = [...document.querySelectorAll('[data-family]')];
    const status = document.querySelector('.pf-announce');
    const available = new Set(cards.map(card => card.dataset.family));
    const apply = (value = new URL(location.href).searchParams.get('grupo')) => {
      const topic = available.has(value) ? value : 'todo';
      for (const card of cards) card.hidden = topic !== 'todo' && topic !== card.dataset.family;
      for (const btn of groups) btn.setAttribute('aria-pressed', String(topic === btn.dataset.topic));
      const count = cards.filter(card => !card.hidden).length;
      status.textContent = count === 1 ? '1 solución' : count + ' soluciones';
    };
    for (const btn of groups) {
      const topic = btn.dataset.topic;
      btn.hidden = topic !== 'todo' && !available.has(topic);
      btn.addEventListener('click', () => {
        const url = new URL(location.href);
        if (topic === 'todo') url.searchParams.delete('grupo');
        else url.searchParams.set('grupo', topic);
        if (location.href !== url.href && location.protocol !== 'file:') history.pushState(null, '', url);
        apply(topic);
      });
    }
    tabs.hidden = available.size < 2;
    window.addEventListener('popstate', () => apply());
    apply();
  }
  const guides = [...document.querySelectorAll('.pf-guides details')];
  if (!guides.length) return;
  const nav = document.querySelector('.userlinks .navbtn');
  const base = nav?.getAttribute('href');
  const sync = target => {
    const quote = target?.querySelector('.actions a.btn');
    if (nav && base) nav.setAttribute('href', quote?.getAttribute('href') || base);
  };
  const openGuide = () => {
    const target = guides.find(el => '#' + el.id === location.hash);
    sync(target);
    if (!target) return;
    target.open = true;
    target.scrollIntoView({block:'start', behavior:'instant'});
  };
  for (const el of guides) {
    el.addEventListener('toggle', () => {
      if (location.protocol === 'file:') return;
      const url = new URL(location.href);
      if (el.open) url.hash = el.id;
      else if (url.hash === '#' + el.id) {
        const remaining=guides.find(guide=>guide.open);
        url.hash = remaining ? remaining.id : '';
      }
      if (url.href !== location.href) {
        history.replaceState(null, '', url);
        sync(guides.find(guide=>'#'+guide.id===url.hash));
      }
    });
  }
  window.addEventListener('hashchange', openGuide);
  openGuide();
})();
