(() => {
 const all=s=>Array.from(document.querySelectorAll(s)), nav=document.querySelector('#nav'), burger=document.querySelector('#burger');
 const expanders=all('.expand');
 function fold(except=null){
   for(const b of expanders)if(b!==except){
     b.setAttribute('aria-expanded','false');
     document.getElementById(b.getAttribute('aria-controls')).hidden=true;
   }
 }
 function closeNav(){
   fold(); nav.classList.remove('shown');burger.setAttribute('aria-expanded','false');
 }
 burger.addEventListener('click',()=>{
   if(nav.classList.contains('shown'))return closeNav();
   nav.classList.add('shown');burger.setAttribute('aria-expanded','true');nav.querySelector('a').focus()
 });
 for(const b of expanders)b.addEventListener('click',()=>{
   const box=document.getElementById(b.getAttribute('aria-controls'));
   fold(b);box.hidden=!box.hidden;b.setAttribute('aria-expanded',String(!box.hidden))
 });
 document.addEventListener('keydown',ev=>{
   if(ev.key!=='Escape')return;
   const opened=expanders.find(b=>b.getAttribute('aria-expanded')==='true');
   if(opened){fold();opened.focus()}else if(nav.classList.contains('shown')){closeNav();burger.focus()}
 });
 document.addEventListener('click',e=>{if(!e.target.closest('.bar')||e.target.closest('a'))closeNav()});
 document.addEventListener('focusin',e=>{
   if(!nav.contains(e.target)&&!burger.contains(e.target))closeNav();
   else expanders.forEach(b=>{if(!b.parentElement.contains(e.target)&&b.getAttribute('aria-expanded')==='true')fold()})
 });
 window.matchMedia('(max-width:995px)').addEventListener('change',closeNav);
 all('[data-print]').forEach(b=>b.onclick=()=>window.print());
 all('[data-share]').forEach(b=>b.onclick=async()=>{
   const msg=b.parentNode.querySelector('[role=status]');
   if(location.protocol==='file:'){msg.textContent='Estás en una copia local. Guarda la ficha en PDF para compartirla.';return}
   const url=location.origin+location.pathname;
   try{await navigator.clipboard.writeText(url);msg.textContent='Enlace copiado.'}
   catch{msg.textContent=url}
 });
 const page=+document.body.dataset.page;
 if([3,4].includes(page)){
   const sector=new URLSearchParams(location.search).get('sector');
   if(["mineria", "infraestructura", "industria", "obra-civil", "agro", "avicola", "transporte", "energia", "telecomunicaciones", "comercio"].includes(sector)){
     all('main a[href*="modalidad="]').forEach(a=>{let url=new URL(a.href);url.searchParams.set('sector',sector);a.href=url.href})
   }
 }
 if(page===1){
   const legacy={'#servicios':'soluciones','#contacto':'atencion','#blog':'guias','#nosotros':'empresa','#cotizar':'cotizar','#soluciones':'soluciones','#pulso':'pulso','#empresa':'empresa','#experiencia':'experiencia'};
   const dest=legacy[location.hash.toLowerCase()];
   if(typeof dest==='string'&&dest&&document.querySelector('a[href$="'+dest+'/"]'))location.replace(dest+'/')
 }
})();
(() => {
 const stages=document.querySelectorAll('.stage');
 if(stages.length&&'IntersectionObserver'in window){
  const links=[...document.querySelectorAll('.steps a')];
  const active=new IntersectionObserver(entries=>{
   for(const row of entries)if(row.isIntersecting){
    links.forEach(link=>{
     const current=link.hash==='#'+row.target.id;
     link.classList.toggle('active',current);
     if(current) link.setAttribute('aria-current','step');else link.removeAttribute('aria-current')
    })
   }
  },{rootMargin:'-25% 0px -38% 0px'});
  stages.forEach(s=>active.observe(s))
 }
 // Eventos locales sin valores del formulario. Integrar el proveedor de medición al aprobar su uso.
 if(document.body.dataset.mode!=='live')return;
 const page=Number(document.body.dataset.page);
 const signal=event=>window.dispatchEvent(new CustomEvent('ci:actividad',{detail:{page,event}}));
 const views={2:'comparar_modalidad',3:'ver_solucion',4:'ver_solucion',8:'abrir_evidencia',9:'abrir_evidencia',16:'abrir_evidencia'};
 if(views[page])signal(views[page]);
 document.querySelector('#cp-cotizar form')?.addEventListener('input',()=>signal('iniciar_solicitud'),{once:true});
 document.querySelector('#cp-ref')?.addEventListener('ci:registro',()=>signal('solicitud_recibida'));
 document.addEventListener('click',e=>{
  if(e.target.closest('.directory a'))signal('abrir_canal_atencion');
  if(e.target.closest('a[data-pqr],a[data-module="pqr"]'))signal('abrir_pqrs');
  if(page===16&&e.target.closest('[data-print]'))signal('imprimir_ficha')
 })
})();
