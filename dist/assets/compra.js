(() => {
 const root=document.querySelector('.cp');
 if (!root) return;
 const form=root.querySelector('form'), f=form.elements, $=id=>document.getElementById('cp-'+id);
 const quote=root.id==='cp-cotizar', live=document.body.dataset.mode==='live';
 const fields=['municipio','departamento','porConfirmar','modalidad','frecuencia','acceso'];
 const storage='ci.cobertura', params=new URLSearchParams(location.search);
 const read=k=>f[k].type==='checkbox'?f[k].checked:f[k].value.trim();
 function set(k,v){
   const el=f[k];if(!el)return;
   if(el.type==='checkbox') el.checked=v===true;
   else if(typeof v==='string' && (el.type!=='select-one'||Array.from(el.options).some(o=>o.value===v))) el.value=v.slice(0,120);
 }
 function sync(){
   f.municipio.required=f.departamento.required=!f.porConfirmar.checked;
   for(const e of form.querySelectorAll('input')) e.setCustomValidity(e.required && e.type==='text' && e.value && !e.value.trim()?'Escribe un valor válido.':'');
   if(!quote) return;
   const tel=read('telefono');
   f.telefono.setCustomValidity(tel && (!/^\+?[\d ()-]+$/.test(tel)||!/^\d{7,15}$/.test(tel.replace(/\D/g,'')))?'Revisa el teléfono. Incluye entre 7 y 15 dígitos.':'');
   f.email.setCustomValidity(!tel&&!read('email')?'Escribe tu correo o tu teléfono.':read('email')&&!/^[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+$/.test(read('email'))?'Incluye el dominio completo del correo.':'');
 }
 const sections=[...form.querySelectorAll('section')], steps=[...form.querySelectorAll('li')];
 let step=0,key='',last='',summary='',pending=false;
 function show(n,focus=true){
   step=n;
   sections.forEach((s,i)=>{
     s.hidden=i!==n;
     s.querySelectorAll('input,select,textarea').forEach(el=>el.disabled=i!==n);
   });
   steps.forEach((li,i)=>li.setAttribute('aria-current',i===n?'step':'false'));
   if(focus){const title=sections[n].querySelector('h2');title.focus({preventScroll:true});title.scrollIntoView({block:'start',behavior:'instant'})}
 }
 function init(){
   const context={};
   for(const k of ['modalidad','sector']){
     const v=params.get(k);
     if(v && ((k==='sector'?["mineria", "infraestructura", "industria", "obra-civil", "agro", "avicola", "transporte", "energia", "telecomunicaciones", "comercio"]:['maquina','tanque','asesoria','ingenieria','respaldo']).includes(v))) context[k]=v;
   }
   if(quote){
     try{
       const raw=sessionStorage.getItem(storage);
       sessionStorage.removeItem(storage);
       const data=JSON.parse(raw);
       if(data && Date.now()-data.time<120000) fields.forEach(k=>set(k,data[k]));
     }catch{}
     f.autorizacion.hidden=false;
     f.autorizacion.parentElement.hidden=!live;
     f.autorizacion.required=live;
     $('send').hidden=!live;
     if(live){
       $('mode').textContent='Solicitud comercial';
       $('note').textContent='Al finalizar guarda la referencia de tu solicitud.';
     }
     set('sector',context.sector);

     f.fecha.min=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Bogota'}).format(new Date());
     show(0,false);
   }
   set('modalidad',context.modalidad);
   sync();
   form.hidden=false;
   return context;
 }
 const context=init();
 form.addEventListener('input',sync);
 form.addEventListener('change',sync);
 const labels={municipio:'Municipio',departamento:'Departamento',porConfirmar:'Ubicación por confirmar',modalidad:'Servicio',frecuencia:'Frecuencia',acceso:'Acceso',sede:'Sede',sector:'Sector',volumen:'Galones por entrega',fecha:'Fecha deseada',variasSedes:'Varias sedes',notas:'Detalles',empresa:'Empresa',nombre:'Nombre',email:'Correo',telefono:'Teléfono'};
 function payload(){
   const data=Object.fromEntries(Object.keys(labels).map(k=>[k,read(k)]));
   data.interes='';
   data.autorizacion=read('autorizacion');
   return data;
 }
 function review(){
   const list=document.createElement('dl');
   summary='Solicitud de cotización'+' · C.I. Centro\n';
   for(const [k,label] of Object.entries(labels)){
     const e=f[k],dt=document.createElement('dt'),dd=document.createElement('dd');
     dt.textContent=label;
     dd.textContent=e.type==='checkbox'?(e.checked?'Sí':'No'):e.type==='select-one'?e.selectedOptions[0].text:read(k)||'Por confirmar';
     list.append(dt,dd);
     summary+=label+': '+dd.textContent+'\n';
   }
   $('summary').replaceChildren(list);
   $('status').textContent='';
 }
 form.addEventListener('submit',async ev=>{
   ev.preventDefault();
   if(pending)return;
   sync();
   if(!form.reportValidity())return;
   if(!quote){
     try{sessionStorage.setItem(storage,JSON.stringify({time:Date.now(),...Object.fromEntries(fields.map(k=>[k,read(k)]))}))}catch{}
     const target=new URL($('next').href);
     delete context.modalidad;
     target.search=new URLSearchParams(context);
     location.assign(target.href);
     return;
   }
   if(step<2){
     if(step===1)review();
     show(step+1);
     return;
   }
   if(!live||step!==2)return;
   if(document.body.dataset.preview){$("status").textContent="Vista privada. Las solicitudes no se envían desde la vista previa.";return;}
   pending=true;
   const buttons=sections[2].querySelectorAll('button');
   buttons.forEach(b=>b.disabled=true);
   $('status').textContent='Registrando solicitud…';
   const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),20000);
   try{
     const body=JSON.stringify(payload());
     if(last!==body){key=crypto.randomUUID();last=body}
     const response=await fetch('/api/solicitudes',{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key},body,signal:controller.signal});
     if(!response.ok){if(response.status===422||response.status===400)throw Error('invalid');throw Error();}
     const {reference}=await response.json();
     if(typeof reference!=='string'||!reference.trim())throw Error();
     $('ref').textContent='Referencia de tu solicitud: '+reference;
     $('ref').dispatchEvent(new Event('ci:registro'));
     show(3);
   }catch(err){
     $('status').textContent=err.message==='invalid'?'Revisa los datos de la operación y del contacto. Si el problema continúa, escribe a Comercial.':'No pudimos confirmar el registro. Reintenta sin cambiar los datos o consulta a Comercial antes de enviar otra solicitud.';
     $('send').textContent='Reintentar envío';
   }finally{
     clearTimeout(timeout);pending=false;
     buttons.forEach(b=>b.disabled=false);
   }
 });
 if(quote){
   form.querySelectorAll('[data-step]').forEach(b=>b.onclick=()=>show(Number(b.dataset.step)));
   $('download').onclick=()=>{
     const link=document.createElement('a');
     link.href=URL.createObjectURL(new Blob(['\ufeff',summary],{type:'text/plain;charset=utf-8'}));
     link.download='Solicitud-CI-Centro.txt';link.click();
     setTimeout(()=>URL.revokeObjectURL(link.href),30000);
   };
   $('copy').onclick=async()=>{
     try{await navigator.clipboard.writeText(summary);$('status').textContent='Resumen copiado.'}
     catch{$('status').textContent='Tu navegador bloqueó la copia. Puedes descargar la solicitud.'}
   };
 }
 window.addEventListener('pagehide',()=>{
   form.reset();summary=key=last='';
   if(quote){$('summary').replaceChildren();$('status').textContent='';$('ref').textContent='';show(0,false)}
 });
 window.addEventListener('pageshow',ev=>{if(ev.persisted)init()});
})();
