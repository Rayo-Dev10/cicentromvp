(() => {
 const root=document.querySelector('.cp');
 if (!root) return;
 const form=root.querySelector('form'), f=form.elements, $=id=>document.getElementById('cp-'+id);
 const quote=root.id==='cp-cotizar', live=document.body.dataset.mode==='live';
 const fields=['municipio','departamento','porConfirmar','modalidad','frecuencia','acceso'];
 const storage='ci.cobertura', params=new URLSearchParams(location.search);
 // El catálogo de la API recibe las dos modalidades juntas como asesoría con un detalle explícito.
 const combinedNote='Necesitamos ACPM a boca de máquina y a tanque.';
 const noteLimit=quote?f.notas.maxLength:0;
 const expandedServices=['respaldo','ingenieria','ambas'];
 const today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Bogota'}).format(new Date());
 const hints={
   asesoria:'Describe qué equipos o instalaciones necesitas atender.',
   maquina:'Indica el tipo de maquinaria y los turnos del frente de trabajo.',
   tanque:'Indica el tipo de depósito y la ventana de recepción.',
   ambas:'Si conoces el reparto, indica cuántos galones van a la maquinaria y cuántos al tanque.',
   ingenieria:'Describe la instalación y el trabajo que necesitas. En volumen puedes elegir «No aplica».',
   respaldo:'Indica si tienes planta eléctrica y qué servicio necesitas respaldar.'
 };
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
   const service=read('modalidad');
   const limit=service==='ambas'?noteLimit-combinedNote.length-1:noteLimit;
   f.notas.setCustomValidity(read('notas').length>limit?'Reduce los detalles a '+limit+' caracteres para incluir las dos modalidades.':'');
   $('sites').hidden=!read('variasSedes');
   const hint=hints[service]+' Evita coordenadas, rutas sensibles y datos de terceros. Máximo '+limit+' caracteres.';
   if($('hint').textContent!==hint)$('hint').textContent=hint;
   const tel=read('telefono');
   f.telefono.setCustomValidity(tel && (!/^\+?[\d ()-]+$/.test(tel)||!/^\d{7,15}$/.test(tel.replace(/\D/g,'')))?'Revisa el teléfono. Incluye entre 7 y 15 dígitos.':'');
   f.email.setCustomValidity(!tel&&!read('email')?'Escribe tu correo o tu teléfono.':read('email')&&!/^[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+$/.test(read('email'))?'Incluye el dominio completo del correo.':'');
 }
 const sections=[...form.querySelectorAll('section')], steps=[...form.querySelectorAll('li')];
 let step=0,key='',last='',summary='',registered='',pending=false;
 let waitUntil=0,timer,controller;
 function clearDateError(){
   $('date-error').hidden=true;
   f.fecha.removeAttribute('aria-invalid');
   f.fecha.setCustomValidity('');
 }
 function dateError(){
   $('options').open=true;
   const msg='Elige hoy o una fecha posterior, o deja la fecha en blanco.';
   $('date-error').textContent=msg;
   $('date-error').hidden=false;
   f.fecha.setAttribute('aria-invalid','true');
   f.fecha.setCustomValidity(msg);
   f.fecha.focus();
 }
 function allowSubmit(){
   const seconds=Math.ceil((waitUntil-Date.now())/1000);
   clearTimeout(timer);
   $('send').disabled=pending||seconds>0;
   if(seconds>0){
     $('send').textContent='Reintentar en '+Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');
     timer=setTimeout(allowSubmit,1000);
   }else if(waitUntil){
     waitUntil=0;
     $('send').textContent='Reintentar envío';
     $('status').textContent='Ya puedes volver a intentar el envío.';
   }
 }
 function show(n,focus=true){
   step=n;
   $('steps').hidden=n===3;
   sections.forEach((s,i)=>{
     s.hidden=i!==n;
     s.querySelectorAll('input,select,textarea').forEach(el=>el.disabled=i!==n);
   });
   steps.forEach((li,i)=>li.setAttribute('aria-current',i===n?'step':'false'));
   if(focus){
     sections[n].querySelector('h2').focus({preventScroll:true});
     root.querySelector('.cp-panel').scrollIntoView({block:'start',behavior:'instant'});
   }
 }
 function init(){
   const context={};
   for(const k of ['modalidad','sector']){
     const v=params.get(k);
     if(v && ((k==='sector'?["mineria", "infraestructura", "industria", "obra-civil", "agro", "avicola", "transporte", "energia", "telecomunicaciones", "comercio"]:['maquina','tanque','asesoria','ingenieria','respaldo']).includes(v))) context[k]=v;
   }
   if(params.get('modalidad')==='ambas'||(params.get('ambas')==='1' && (!context.modalidad||context.modalidad==='asesoria')))context.modalidad='ambas';
   if(quote){
     let transfer=false;
     try{
       const raw=sessionStorage.getItem(storage);
       sessionStorage.removeItem(storage);
       const data=JSON.parse(raw);
       if(params.has('cobertura') && data && Date.now()>=data.time && Date.now()-data.time<120000){
         fields.forEach(k=>set(k,data[k]));
         transfer=true;
       }
     }catch{}
     $('transfer').hidden=!params.has('cobertura');
     $('transfer').textContent=transfer?'Revisa los datos que ingresaste en Cobertura. Puedes ajustarlos aquí.':'No pudimos recuperar la ubicación. Escríbela de nuevo o marca «Aún estoy eligiendo la sede».';
     f.autorizacion.hidden=false;
     f.autorizacion.parentElement.hidden=!live;
     f.autorizacion.required=live;
     $('send').hidden=!live;
     set('sector',context.sector);
     f.fecha.min=today();
     clearDateError();
     show(0,false);
   }
   set('modalidad',context.modalidad);
   if(quote){
     $('options').open=Boolean(expandedServices.includes(read('modalidad'))||read('acceso')||read('frecuencia')!=='Por definir');
   }
   sync();
   $('alternative').hidden=true;
   form.hidden=false;
   return context;
 }
 const context=init();
 form.addEventListener('input',sync);
 form.addEventListener('change',sync);
 const labels={municipio:'Municipio',departamento:'Departamento',porConfirmar:'Ubicación',modalidad:'Servicio',frecuencia:'Frecuencia',acceso:'Acceso',sede:'Sede',sector:'Sector',volumen:'Galones por entrega',fecha:'Fecha deseada',variasSedes:'Varias sedes',notas:'Detalles',empresa:'Empresa',nombre:'Nombre',email:'Correo',telefono:'Teléfono'};
 function payload(){
   const data=Object.fromEntries(Object.keys(labels).map(k=>[k,read(k)]));
   if(data.modalidad==='ambas'){
     data.modalidad='asesoria';
     data.notas=combinedNote+(data.notas?'\n'+data.notas:'');
   }
   data.interes='';
   data.autorizacion=read('autorizacion');
   return data;
 }
 function review(){
   const list=document.createElement('dl');
   registered='';
   summary='';
   for(const [k,label] of Object.entries(labels)){
     const value=read(k);
     // El servidor conserva sus valores de catálogo. La copia del solicitante
     // resume únicamente los datos que aportó, sin inventar tareas pendientes.
     if(!value || (k==='sector'&&value==='otro') ||
        ((k==='volumen'||k==='frecuencia')&&value==='Por definir'))continue;
     const e=f[k],dt=document.createElement('dt'),dd=document.createElement('dd');
     dt.textContent=label;
     if(k==='porConfirmar')dd.textContent='Aún estoy eligiendo la sede';
     else if(k==='modalidad'&&value==='ambas')dd.textContent='ACPM a boca de máquina y a tanque';
     else if(k==='fecha')dd.textContent=value.split('-').reverse().join('/');
     else dd.textContent=e.type==='checkbox'?'Sí':e.type==='select-one'?e.selectedOptions[0].text:value;
     list.append(dt,dd);
     summary+=label+': '+dd.textContent+'\n';
   }
   $('summary').replaceChildren(list);
   if(!waitUntil)$('status').textContent='';
   $('copy-status').textContent='';
 }
 function copyText(){
   const status=registered?'Referencia de registro: '+registered:'Copia sin referencia de registro';
   return 'Solicitud de cotización · C.I. Centro\n'+status+'\n\n'+summary+
          '\nContacto comercial: comercial@cicentro.com.co\n';
 }
 form.addEventListener('submit',async ev=>{
   ev.preventDefault();
   if(pending||step===3||(step===2 && Date.now()<waitUntil))return;
   if(quote && step===0)f.fecha.min=today();
   sync();
   if(!form.reportValidity())return;
   if(!quote){
     try{sessionStorage.setItem(storage,JSON.stringify({time:Date.now(),...Object.fromEntries(fields.map(k=>[k,read(k)]))}))}catch{}
     const target=new URL($('next').href);
     const service=read('modalidad');
     const selection=service==='ambas'?{modalidad:'asesoria',ambas:'1'}:{modalidad:service};
     target.search=new URLSearchParams({...context,...selection,cobertura:'1'});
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
   const active=controller=new AbortController();
   const timeout=setTimeout(()=>active.abort(),20000);
   try{
     const body=JSON.stringify(payload());
     if(last!==body){key=crypto.randomUUID();last=body}
     const response=await fetch('/api/solicitudes',{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key},body,signal:controller.signal});
     const data=await response.json().catch(()=>null);
     if(active!==controller)return;
     if(response.status===429){
       const seconds=Number(response.headers.get('Retry-After'));
       waitUntil=Date.now()+(Number.isFinite(seconds)&&seconds>0?seconds:600)*1000;
       $('status').textContent='Hay varios intentos recientes. Espera a que se habilite el envío. Puedes guardar la solicitud mientras tanto.';
       return;
     }
     if(response.status===422 && data?.field==='fecha'){
       show(0);f.fecha.min=today();dateError();return;
     }
     if(!response.ok){
       const messages={
         400:'Revisa los datos de la operación, el correo o teléfono y la autorización de contacto.',
         403:'El formulario no está disponible en esta sesión. Guarda la solicitud y comunícate con Comercial.',
         409:'Esta referencia corresponde a otra solicitud. Consulta a Comercial antes de enviar una nueva.',
         422:'Revisa los datos antes de enviar la solicitud.'
       };
       if(messages[response.status]){$('status').textContent=messages[response.status];return}
       throw Error();
     }
     const reference=data?.reference;
     if(typeof reference!=='string'||!reference.trim())throw Error();
     $('ref').textContent='Referencia de tu solicitud: '+reference;
     registered=reference;
     $('confirmation').append($('summary'));
     $('receipt').append($('tools'));
     $('copy-status').textContent='';
     $('ref').dispatchEvent(new Event('ci:registro'));
     show(3);
   }catch{
     if(active!==controller)return;
     $('status').textContent='No pudimos confirmar el registro. Reintenta sin cambiar los datos o consulta a Comercial antes de enviar otra solicitud.';
     $('send').textContent='Reintentar envío';
   }finally{
     clearTimeout(timeout);
     if(active===controller){
       controller=null;pending=false;
       buttons.forEach(b=>b.disabled=false);
       allowSubmit();
     }
   }
 });
 if(quote){
   const navButton=document.querySelector('header .navbtn');
   if(navButton && navButton.pathname===location.pathname){
     navButton.addEventListener('click',event=>{
       if(event.defaultPrevented||event.ctrlKey||event.metaKey||event.altKey||event.shiftKey)return;
       event.preventDefault();
       show(step);
     });
   }
   f.fecha.addEventListener('input',clearDateError);
   f.fecha.addEventListener('invalid',()=>{
     $('options').open=true;
     if(f.fecha.validity.rangeUnderflow)dateError();
   });
   f.notas.addEventListener('invalid',()=>{$('options').open=true;});
   f.modalidad.addEventListener('change',()=>{
     if(expandedServices.includes(read('modalidad')))$('options').open=true;
   });
   form.querySelectorAll('[data-step]').forEach(b=>b.onclick=()=>show(Number(b.dataset.step)));
   $('download').onclick=()=>{
     const link=document.createElement('a');
     link.href=URL.createObjectURL(new Blob(['\ufeff',copyText()],{type:'text/plain;charset=utf-8'}));
     link.download=/^CI-[0-9A-F]{16}$/.test(registered)?'Solicitud-'+registered+'.txt':'Solicitud-CI-Centro.txt';
     link.click();
     setTimeout(()=>URL.revokeObjectURL(link.href),30000);
   };
   $('copy').onclick=async()=>{
     try{await navigator.clipboard.writeText(copyText());$('copy-status').textContent='Resumen copiado.'}
     catch{$('copy-status').textContent='Tu navegador bloqueó la copia. Puedes descargar la solicitud.'}
   };
 }
 window.addEventListener('pagehide',()=>{
   form.reset();registered=summary=key=last='';
   if(quote){
     controller?.abort();controller=null;
     clearTimeout(timer);waitUntil=0;pending=false;
     sections[2].insertBefore($('summary'),sections[2].querySelector('.cp-actions'));
     sections[2].insertBefore($('tools'),sections[2].querySelector('.cp-help'));
     sections[2].querySelectorAll('button').forEach(b=>b.disabled=false);
     $('send').textContent='Enviar solicitud';
     $('confirmation').open=false;
     $('summary').replaceChildren();$('status').textContent='';$('copy-status').textContent='';$('ref').textContent='';
     show(0,false);
   }
 });
 window.addEventListener('pageshow',ev=>{if(ev.persisted)init()});
})();
