(() => {
  const section = document.querySelector('#referencias');
  if (section) {
    const rail = section.querySelector('.brand-track');
    const originals = rail.querySelector('ul');
    const control = section.querySelector('button');
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    const viewport=section.querySelector('.brand-window');
    const previous=section.querySelector('[data-logo-prev]');
    const next=section.querySelector('[data-logo-next]');
    function move(direction){
      const step=originals.firstElementChild.getBoundingClientRect().width;
      if (reduced.matches) {
        viewport.scrollBy({left:direction*step,behavior:'instant'});
        return;
      }
      const animation=rail.getAnimations().find(item=>item.animationName==='brand-loop');
      if(!animation)return;
      const duration=animation.effect.getTiming().duration;
      animation.currentTime=(Number(animation.currentTime)+duration+direction*duration*step/originals.offsetWidth)%duration;
    }
    previous.hidden=next.hidden=false;
    previous.addEventListener('click',()=>move(-1));
    next.addEventListener('click',()=>move(1));
    viewport.addEventListener('keydown',ev=>{
      if(!['ArrowLeft','ArrowRight'].includes(ev.key))return;
      ev.preventDefault();move(ev.key==='ArrowLeft'?-1:1);
    });
    const flow = () => {
      rail.querySelector('ul[aria-hidden]')?.remove();
      section.classList.toggle('brand-loop', !reduced.matches);
      control.hidden = reduced.matches;
      viewport.scrollLeft=0;
      if (reduced.matches) return;
      const copy = originals.cloneNode(true);
      copy.setAttribute('aria-hidden', 'true');
      copy.inert = true;
      copy.querySelectorAll('img').forEach(img => img.alt = '');
      rail.append(copy);
      rail.style.setProperty('--duration', originals.offsetWidth / 27 + 's');
    };
    control.addEventListener('click', () => {
      const stopped = section.classList.toggle('is-paused');
      control.textContent = stopped ? 'Reanudar' : 'Pausar';
      control.setAttribute('aria-label', control.textContent + ' el movimiento de los logos');
    });
    reduced.addEventListener('change', flow);
    flow();
    new ResizeObserver(()=>{rail.style.setProperty('--duration',originals.offsetWidth/27+'s')}).observe(originals);
  }

  const tabs = document.querySelector('.field-tabs');
  if (!tabs) return;
  const groups = Array.from(document.querySelectorAll('.field-set'));
  const buttons = tabs.querySelectorAll('button');
  function show(which, revealFirst) {
    let total = 0;
    for (const group of groups) {
      group.hidden = which !== '0' && group.dataset.group !== which;
      if (group.hidden) continue;
      total += group.querySelectorAll('details').length;
      if (revealFirst && which !== '0' && !group.querySelector('details[open]')) {
        group.querySelector('details').open = true;
      }
    }
    for (const b of buttons) b.setAttribute('aria-pressed', String(b.dataset.scene === which));
    document.querySelector('.field-count').textContent = total + ' situaciones de operación';
  }
  function follow() {
    const panel = document.getElementById(location.hash.slice(1));
    if (!panel || !panel.matches('.field-set details')) return;
    if (panel.closest('.field-set').hidden) show('0', false);
    panel.open = true;
    requestAnimationFrame(() => panel.scrollIntoView({block:'start'}));
  }
  for (const b of buttons) b.addEventListener('click', () => {
    show(b.dataset.scene, true);
    if (location.hash) history.replaceState(null, '', location.pathname + location.search);
  });
  tabs.hidden = false;
  window.addEventListener('hashchange', follow);
  follow();
})();
