// <picture> elige por compatibilidad, pero una descarga dañada no cambia de formato.
(() => {
 function recover(img) {
   if (!img || img.tagName !== 'IMG' || !img.complete || img.naturalWidth) return;
   const source = img.closest('picture.ci-photo')?.querySelector('source[type="image/avif"]');
   if (source && /\.avif(?:$|[?#])/.test(img.currentSrc)) {
     source.remove();
     return;
   }
   if (img.hasAttribute('srcset') && img.getAttribute('src')?.startsWith('/assets/')) {
     const variant = img.currentSrc && img.currentSrc !== img.src;
     img.removeAttribute('srcset');
     if (variant) return;
   }
   const fallback = img.dataset.jpeg;
   if (!fallback || !fallback.startsWith('/assets/variantes/')) return;
   delete img.dataset.jpeg;
   if (source) source.remove();
   img.src = fallback;
 }
 document.addEventListener('error', e => recover(e.target), true);
 document.querySelectorAll('img[data-jpeg],img[srcset]').forEach(recover);
})();
(() => {
 const all=s=>Array.from(document.querySelectorAll(s)), nav=document.querySelector('#nav'), burger=document.querySelector('#burger');
 const expanders=all('.expand');
 function fold(except=null){
   for(const b of expanders)if(b!==except&&b.getAttribute('aria-expanded')==='true'){
     b.setAttribute('aria-expanded','false');
     document.getElementById(b.getAttribute('aria-controls')).hidden=true;
   }
 }
 function closeNav(){
   fold(); if(!nav.classList.contains('shown'))return; nav.classList.remove('shown');burger.setAttribute('aria-expanded','false');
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
   else {
     const collapsed=expanders.some(b=>!b.parentElement.contains(e.target)&&b.getAttribute('aria-expanded')==='true');
     if(collapsed)fold();
     if(nav.classList.contains('shown')&&nav.contains(e.target)){
       requestAnimationFrame(()=>{
         if(document.activeElement!==e.target)return;
         const box=nav.getBoundingClientRect(),target=e.target.getBoundingClientRect();
         if(target.top<box.top+4)nav.scrollTop+=target.top-box.top-8;
         else if(target.bottom>box.bottom-4)nav.scrollTop+=target.bottom-box.bottom+8;
       });
     }
   }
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
 const selected=new URLSearchParams(location.search).get('sector');
 if([3,4,21,22].includes(page)){
   const sector=["mineria","infraestructura","industria","obra-civil","agro","avicola","transporte","energia","telecomunicaciones","comercio"].includes(selected)?selected:'';
   const mode={3:'maquina',4:'tanque',21:'ingenieria',22:'respaldo'}[page];
   for(const link of all('a[href]')){
     const target=new URL(link.href);
     if(target.origin!==location.origin)continue;
     if(/\/(cotizar|cobertura)\/(index\.html)?$/.test(target.pathname)){
       if(!target.searchParams.has('modalidad')&&!target.searchParams.has('linea'))target.searchParams.set('modalidad',mode);
     }else if(!target.pathname.includes('/soluciones/'))continue;
     if(sector)target.searchParams.set('sector',sector);
     link.href=target.href;
   }
 }
 // Conservar el sector cuando una visita pasa por el detalle o la ficha.
 const sectorIds=['mineria','infraestructura','industria','obra-civil','agro','avicola','transporte','energia','telecomunicaciones','comercio'];
 if(sectorIds.includes(selected) && (document.querySelector('.pf-hero')||document.querySelector('[data-supplier]'))){
   for(const link of all('a[href]')){
     const url=new URL(link.href);
     if(url.origin!==location.origin||!/^https?:$/.test(url.protocol))continue;
     if(!/\/(cotizar|cobertura|compras\/ficha-de-proveedor)\/$/.test(url.pathname))continue;
     url.searchParams.set('sector',selected);
     link.setAttribute('href',url.pathname+url.search+url.hash);
   }
 }
 const quoteLink=document.querySelector('.userlinks .navbtn');
 if(quoteLink&&document.querySelector('.pf-sector')){
   const fallback=quoteLink.getAttribute('href');
   const sync=()=>{
     const article=document.getElementById(location.hash.slice(1));
     const action=article?.matches('.pf-sector article')?article.querySelector('a[href*="?linea="]'):null;
     quoteLink.setAttribute('href',action?.getAttribute('href')||fallback);
   };
   window.addEventListener('hashchange',sync);
   sync();
 }
 const rail=document.querySelector('.si-rail');
 if(rail && rail.querySelector('.si-play')){
   const track=rail.querySelector('.si-track'),nav=rail.querySelector('.si-nav');
   const play=nav.querySelector('.si-play'),motion=matchMedia('(prefers-reduced-motion: reduce)');
   const cards=Array.from(track.children);
   // Mezcla local por visita. El directorio y los enlaces originales se conservan.
   for(let i=cards.length-1;i>0;i--){
     const j=Math.floor(Math.random()*(i+1));
     [cards[i],cards[j]]=[cards[j],cards[i]];
   }
   // Desactivar el anclaje antes de reordenar evita seguir la tarjeta anterior.
   track.setAttribute("data-loop","");
   track.replaceChildren(...cards);
   let firstMeasure=true;
   let enabled=!motion.matches,inView=!('IntersectionObserver' in window),hover=false;
   let step=0,end=0,frame=0,prev=0,x=0,lastPixel=-1;
   const tick=time=>{
     // Reutilizar cada enlace evita copias en el foco y en los lectores de pantalla.
     x+=Math.min(70,prev?time-prev:0)*.023;
     prev=time;
     if(x>=Math.min(step,end)){
       track.append(track.firstElementChild);
       x-=Math.min(step,end);
     }
     if(Math.round(x)!==lastPixel){
       lastPixel=Math.round(x);
       track.scrollLeft=lastPixel;
     }
     frame=requestAnimationFrame(tick);
   };
   const sync=()=>{
     cancelAnimationFrame(frame);
     frame=prev=0;
     play.textContent=enabled?'Pausar':'Reproducir';
     play.setAttribute('aria-label',play.textContent+' el recorrido de sectores');
     play.toggleAttribute('data-paused',!enabled);
     track.toggleAttribute('data-loop',!nav.hidden);
     if(!enabled||nav.hidden||!inView||hover||document.hidden||step<=0||end<=0)return;
     x=track.scrollLeft;
     lastPixel=Math.round(x);
     frame=requestAnimationFrame(tick);
   };
   const measure=()=>{
     const [a,b]=track.children;
     step=b?b.getBoundingClientRect().left-a.getBoundingClientRect().left:0;
     end=track.scrollWidth-track.clientWidth;
     if(firstMeasure){track.scrollLeft=0;firstMeasure=false}
     nav.hidden=step<=0||end<3;
     sync();
   };
   const stop=()=>{if(enabled){enabled=false;sync()}};
   play.addEventListener('click',()=>{enabled=!enabled;sync()});
   for(const [button,dir] of [[nav.querySelector('.si-prev'),-1],[nav.querySelector('.si-next'),1]]){
     button.addEventListener('click',()=>{
       stop();
       const cur=track.scrollLeft;
       const to=dir>0?(cur>=end-2?0:(Math.floor((cur+2)/step)+1)*step)
                     :(cur<=2?end:(Math.ceil((cur-2)/step)-1)*step);
       track.scrollTo({left:Math.max(0,Math.min(end,to)),behavior:motion.matches?'instant':'smooth'});
     });
   }
   track.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse'){hover=true;sync()}});
   track.addEventListener('pointerleave',()=>{hover=false;sync()});
   track.addEventListener('focusin',stop);
   track.addEventListener('pointerdown',stop,{passive:true});
   track.addEventListener('wheel',event=>{if(event.deltaX||event.shiftKey)stop()},{passive:true});
   rail.addEventListener('keydown',event=>{if(event.key==='Tab')stop()});
   motion.addEventListener('change',event=>{if(event.matches)stop()});
   document.addEventListener('visibilitychange',sync);
   if('IntersectionObserver' in window){
     new IntersectionObserver(entries=>{inView=entries.at(-1).isIntersecting;sync()}).observe(track);
   }
   if('ResizeObserver' in window)new ResizeObserver(measure).observe(track);
   else {window.addEventListener('resize',measure);measure()}
 }
 const filters=document.querySelector('.si-filter');
 if(filters){
   const items=all('.si-grid .si-item');
   const buttons=all('.si-filter button');
   const choice=filters.querySelector('#pf-sector-filter');
   const sectorQuote=quoteLink?.getAttribute('href');
   const original=new Map(items.map(item=>[item,item.getAttribute('href')]));
   const matches=(item,type)=>!type||item.dataset.use.split(' ').includes(type);
   function filter(type,line=""){
     let count=0;
     if(sectorQuote && /^https?:$/.test(quoteLink.protocol) && quoteLink.origin===location.origin){
       const u=new URL(sectorQuote,location.href);
       if(line)u.searchParams.set('linea',line);
       quoteLink.setAttribute('href',line?u.pathname+u.search+u.hash:sectorQuote);
     }
     for(const button of buttons)button.setAttribute('aria-pressed',String(!line&&button.dataset.type===type));
     for(const item of items){
       const apps=[...item.querySelectorAll('[data-guide]')];
       const selectedApp=apps.find(p=>p.dataset.guide===line);
       for(const p of apps)p.hidden=p!==selectedApp;
       item.querySelector('.si-copy p:not([data-guide])').hidden=!!selectedApp;
       item.setAttribute('href',original.get(item)+(selectedApp?'#aplicacion-'+line:''));
       item.hidden=line?!selectedApp:!matches(item,type);
       if(!item.hidden) count++;
     }
     filters.querySelector('[role=status]').textContent=count===1?'1 sector':count+' sectores';
   }
   function choose(type,line=''){
     if(choice)choice.value=line;
     filter(type,line);
     if(location.protocol==='file:')return;
     const url=new URL(location.href);
     for(const [key,value] of [['servicio',line],['uso',type]]) {
       if(value)url.searchParams.set(key,value);else url.searchParams.delete(key);
     }
     history.replaceState(history.state,'',url);
   }
   function restore(){
     const params=new URL(location.href).searchParams;
     const line=params.get('servicio'),type=params.get('uso');
     const validLine=choice&&Array.from(choice.options).some(opt=>opt.value===line);
     const validType=buttons.some(button=>button.dataset.type===type&&!button.hidden);
     if(location.protocol==='file:'){filter('',choice?.value||'');return;}
     if(choice)choice.value=validLine?line:'';
     filter(!validLine&&validType?type:'',choice?.value||'');
   }
   for(const button of buttons){
     button.hidden=!items.some(item=>matches(item,button.dataset.type));
     button.addEventListener('click',()=>choose(button.dataset.type));
   }
   if(choice){
     choice.addEventListener('change',()=>choose('',choice.value));
     for(const opt of [...choice.options])if(opt.value&&!items.some(item=>[...item.querySelectorAll('[data-guide]')].some(p=>p.dataset.guide===opt.value)))opt.remove();
   }
   restore();
   window.addEventListener('pageshow',()=>requestAnimationFrame(restore));
   window.addEventListener('popstate',()=>requestAnimationFrame(restore));
   filters.hidden=items.length<2;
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

;(() => {
 const band=document.querySelector('.ci-stats');
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 if(!band || !window.IntersectionObserver || reduced.matches) return;
 const items=Array.from(band.querySelectorAll('strong span'),el=>{
   el.parentElement.setAttribute('aria-label',el.parentElement.textContent);
   return {el,label:el.textContent,value:Number(el.textContent.replace(',','.'))};
 });
 const observer=new IntersectionObserver(entries=>{
   if(!entries.some(e=>e.isIntersecting))return;
   observer.disconnect();
   const start=performance.now();
   function tick(now){
     const t=reduced.matches?1:Math.min(1,Math.max(0,(now-start)/1450));
     for(const {el,value,label} of items){
       const next=t===1?label:(value*(1-(1-t)**3)).toFixed(label.includes(',')?1:0).replace('.',',');
       if(el.textContent!==next)el.textContent=next;
     }
     if(t<1)requestAnimationFrame(tick);
   }
   requestAnimationFrame(tick);
 },{threshold:0.15});
 observer.observe(band);
})();
