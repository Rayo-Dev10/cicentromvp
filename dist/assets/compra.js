(() => {
 const root=document.querySelector('.cp');
 if (!root) return;
 const form=root.querySelector('form'), f=form.elements, $=id=>document.getElementById('cp-'+id);
 const quote=root.id==='cp-cotizar', live=document.body.dataset.mode==='live';
 const fields=['municipio','departamento','porConfirmar','modalidad','frecuencia','acceso'];
 const storage='ci.cobertura', params=new URLSearchParams(location.search);
 // Los ejemplos son orientativos. Ningún canal se deduce de parámetros o campañas.
 const channelEnabled=()=>quote && live && !!f.canal && !document.body.dataset.preview &&
   !navigator.globalPrivacyControl && navigator.doNotTrack!=='1' &&
   document.querySelector('link[rel="canonical"]')?.href==='https://cicentro.com.co/cotizar/';
 // El canal no forma parte de la clave de reintento, el correo ni el archivo para Comercial.
 function channelHeaders(){
   if(!channelEnabled() || !f.canal.value)return {};
   const headers={'X-CI-Canal':f.canal.dataset.aviso+' '+f.canal.value};
   if(f.paginaAnterior.checked && document.referrer){
     try{
       const previous=new URL(document.referrer);
       const path=previous.pathname;
       if(previous.origin===location.origin && path.length<=180 &&
          /^\/(?:(?:soluciones|sectores|noticias|guias|compras|empresa|atencion|como-entregamos|experiencia)\/(?:[a-z0-9-]+\/)?)?$/.test(path))
          headers['X-CI-Pagina']=path;
     }catch{ /* Si no hay una ruta pública utilizable, basta la respuesta voluntaria. */ }
   }
   return headers;
 }
 const lines={
   asesoria:['Cuéntanos qué necesitas resolver. Te ayudaremos a definir el producto o servicio.',
     'Necesidad de tu empresa','Ej. Compras para una obra','Alcance estimado','Ej. Tres frentes de trabajo'],
   acpm:['Elige cómo recibir el combustible. Si conoces el volumen por visita, indícalo en los detalles.',
     'Equipos o puntos de entrega','Ej. Dos excavadoras y un tanque','Horario de recepción','Ej. Entre 7 y 10 a. m.'],
   almacenamiento:['Describe si necesitas un montaje nuevo, ampliar tu instalación o adecuar un depósito.',
     'Tipo de instalación','Ej. Montaje de un tanque','Capacidad o días de autonomía','Ej. Reserva para cinco días'],
   mantenimiento:['Identifica el equipo y el trabajo que necesitas. Si se presentó una falla, describe el síntoma.',
     'Equipo o instalación','Ej. Bomba de trasiego','Intervención requerida','Ej. Revisión semestral'],
   respaldo:['Indica si necesitas evaluar una planta eléctrica o programar una reposición para una prueba o un corte.',
     'Equipo o proceso que requiere respaldo','Ej. Cámaras de refrigeración','Potencia y autonomía','Ej. Planta de 100 kVA por 4 horas'],
   solar:['Si tienes a mano una factura de energía, consulta el consumo mensual en kWh. Puedes continuar sin conocerlo.',
     'Consumo mensual de energía','Ej. 3.500 kWh al mes','Espacio disponible para los paneles','Ej. Cubierta de 250 m²'],
   urea:['Describe para qué utilizarás la urea. Si tu empresa exige una especificación, inclúyela en los detalles.',
     'Uso o referencia del producto','Ej. Referencia según ficha técnica','Cantidad y presentación','Ej. Diez envases de 20 litros'],
   lubricantes:['Consulta la especificación del fabricante e indica la viscosidad o referencia que requiere tu equipo.',
     'Equipo y especificación','Ej. Motor diésel, SAE 15W-40','Cantidad y presentación','Ej. Seis envases de 4 litros'],
   microfiltracion:['Describe el producto almacenado, su condición y el motivo por el que deseas evaluar la microfiltración.',
     'Producto y condición actual','Ej. Diésel con sedimentos','Volumen por depósito','Ej. Dos depósitos de 2.000 litros'],
   suministros:['Para cotizar varios artículos, escribe la lista con cantidades por referencia en los detalles.',
     'Producto o referencia','Ej. Filtros para maquinaria','Cantidad y unidad de compra','Ej. Tres cajas de doce unidades'],
   calidad:['Indica el producto y el control que exige tu empresa. Puedes relacionar la entrega con su remisión.',
     'Producto o referencia de entrega','Ej. Diésel para la planta','Verificación o soporte requerido','Ej. Control de presencia de agua'],
   formacion:['Describe qué debe aprender el equipo y a quién se dirige la actividad.',
     'Tema u objetivo de la formación','Ej. Recepción en planta','Participantes y disponibilidad','Ej. Dos turnos de diez personas'],
   // Entrada heredada de enlaces que ofrecen ambos servicios técnicos juntos.
   ingenieria:['Indica si necesitas montar una instalación o intervenir un equipo existente.',
     'Instalación o equipo','Ej. Sistema de almacenamiento','Alcance de la intervención','Ej. Revisión de conexiones']
 };
 const today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Bogota'}).format(new Date());
 const hints={
   asesoria:'Describe qué equipos o instalaciones necesitas atender.',
   maquina:'Indica el tipo de maquinaria y los turnos del frente de trabajo.',
   tanque:'Indica el tipo de depósito y la ventana de recepción.',
   ambas:'Si conoces el reparto, indica cuántos galones van a la maquinaria y cuántos al tanque.',
 };
 const read=k=>f[k].type==='checkbox'?f[k].checked:f[k].value.trim();
 function set(k,v){
   const el=f[k];if(!el)return;
   if(el.type==='checkbox') el.checked=v===true;
   else if(typeof v==='string' && (el.type!=='select-one'||Array.from(el.options).some(o=>o.value===v))) el.value=v.slice(0,120);
 }
 // Los productos disponibles proceden del selector ya filtrado por el CMS.
 // ACPM, cuando se incluye, ocupa el primer bloque para mostrar volumen y modalidad.
 let additional=[];
 const notesLimit=line=>line==='suministros'?2500:500;
 const activeLines=()=>Array.from(f.linea.options).filter(opt=>!opt.disabled && Object.hasOwn(lines,opt.value));
 function initSelection(candidate){
   const available=activeLines(), grouped=params.has('lineas');
   const wanted=grouped?[...new Set(params.getAll('lineas').join(',').split(',').map(s=>s.trim().toLowerCase()).filter(Boolean))]:[];
   const eligible=available.filter(opt=>wanted.includes(opt.value)&&!['ingenieria','asesoria'].includes(opt.value));
   eligible.sort((a,b)=>Number(b.value==='acpm')-Number(a.value==='acpm'));
   const single=available.find(opt=>opt.value===candidate);
   const primary=grouped?eligible[0]:single;
   additional=eligible.slice(1);
   const notice=$('selection'),box=$('additional');
   box.replaceChildren();
   const messages=[];
   if(grouped?wanted.length!==eligible.length:!single&&candidate){
     messages.push('Una o más líneas del enlace no están disponibles. Revisa los servicios antes de continuar.');
   }
   if(additional.length){
     messages.push('Solicitud conjunta de '+eligible.length+' líneas. Recibirás una referencia para todas. Indica el lugar principal y, si corresponde, una sede distinta en cada servicio.');
     for(const opt of additional){
       const slug=opt.value, [guide,scope,example,spec,reference]=lines[slug];
       const group=document.createElement('fieldset'), name=document.createElement('legend'), hint=document.createElement('p');
       name.textContent=opt.textContent;
       hint.textContent=guide;
       group.dataset.line=slug;
       group.append(name,hint);
       for(const [key,label,placeholder] of [
           ['alcance',scope,example],['especificacion',spec,reference],
           ['sede','Otra sede o municipio','Si es diferente del principal'],
           ['notas','Detalles adicionales',slug==='suministros'?'Pega la lista con referencias, unidades y cantidades':'Fecha, frecuencia u otras condiciones']
       ]){
         const row=document.createElement('label'),input=document.createElement(key==='notas'?'textarea':'input');
         input.dataset.key=key;
         input.maxLength=key==='notas'?notesLimit(slug):120;
         input.placeholder=placeholder;
         row.textContent=label+' (opcional)';
         row.append(input);
         group.append(row);
       }
       box.append(group);
     }
   }
   notice.textContent=messages.join(' ');
   notice.hidden=!messages.length;
   return primary?.value||'asesoria';
 }
 function extraValues(){
   return [...$('additional').children].map(group=>{
     const record={linea:group.dataset.line};
     for(const el of group.querySelectorAll('[data-key]'))record[el.dataset.key]=el.value.trim();
     return record;
   });
 }
 const previous=new Map();
 let current='';
 const included=k=>!f[k].closest('[data-cp-lines][hidden]');
 function configure(){
   const line=read('linea');
   if(current===line)return;
   // Al cambiar de línea, conservar su borrador solo en memoria y nunca enviarlo en otra.
   const scoped=['alcance','especificacion','notas','modalidad','volumen'];
   if(current){
     previous.set(current,Object.fromEntries(scoped.map(k=>[k,f[k].value])));
     const draft=previous.get(line);
     for(const k of scoped) f[k].value=draft?.[k]??f[k].options?.[0].value??'';
   }
   current=line;
   f.notas.maxLength=notesLimit(line);
   const [guide,requirement,example,spec,reference]=lines[line];
   $('scope').textContent=guide;
   $('requirement').textContent=requirement;
   $('spec').textContent=spec;
   f.alcance.placeholder=example;
   f.especificacion.placeholder=reference;
   $('extra').textContent=line==='acpm'?'Volumen, fechas y otras sedes':'Fecha, sedes y otros detalles';
   for(const row of form.querySelectorAll('[data-cp-lines]')){
     row.hidden=!row.dataset.cpLines.split(' ').includes(line);
   }
   const excluded=[];
   if(!included('frecuencia')&&read('frecuencia')!=='Por definir')excluded.push('frecuencia');
   if(!included('acceso')&&read('acceso'))excluded.push('acceso');
   if(excluded.length){
     $('scope').textContent+=' Esta línea omite los campos de '+excluded.join(' y ')+'. Si necesitas conservarlos en la solicitud, inclúyelos en los detalles o vuelve a la línea anterior.';
   }
   if(step===0)enableStep();
 }
 function enableStep(){
   sections.forEach((s,i)=>{
     s.hidden=i!==step;
     s.querySelectorAll('input,select,textarea').forEach(el=>el.disabled=i!==step||!!el.closest('[data-cp-lines][hidden]')||(el===f.linea&&additional.length>0));
   });
 }
 function sync(){
   f.municipio.required=f.departamento.required=!f.porConfirmar.checked;
   for(const e of form.querySelectorAll('input')) e.setCustomValidity(e.required && e.type==='text' && e.value && !e.value.trim()?'Escribe un valor válido.':'');
   if(!quote) return;
   configure();
   if(f.canal){
     $('source').hidden=!channelEnabled();
     $('previous').hidden=$('source').hidden || !f.canal.value;
     if($('previous').hidden)f.paginaAnterior.checked=false;
   }
   $('sites').hidden=!read('variasSedes');
   const hint=(current==='acpm'?hints[read('modalidad')]+' ':'')+'Evita coordenadas, rutas sensibles y datos de terceros. Máximo '+f.notas.maxLength+' caracteres.';
   if($('hint').textContent!==hint)$('hint').textContent=hint;
   const sheet=$('sheet');
   if(sheet){
     const url=new URL(sheet.href);
     url.search=['asesoria','ingenieria'].includes(current)?'':'?lineas='+[current,...additional.map(el=>el.value)].join(',');
     if(read('sector')!=='otro')url.searchParams.set('sector',read('sector'));
     if(sheet.href!==url.href)sheet.href=url.href;
   }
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
   enableStep();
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
     previous.clear();
     current='';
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
     if(f.canal){
       f.canal.value='';
       f.paginaAnterior.checked=false;
     }
     $('send').hidden=!live;
     set('sector',context.sector);
     f.fecha.min=today();
     clearDateError();
     const requested=params.get('linea');
     const mode=context.modalidad;
     const legacy=['maquina','tanque','ambas'].includes(mode)?'acpm':mode;
     const candidate=requested??legacy;
     const line=initSelection(candidate);
     const engineering=f.linea.querySelector('[value="ingenieria"]');
     if(engineering)engineering.hidden=line!=='ingenieria';
     set('linea',line);
     if(line==='acpm')set('modalidad',mode);
     show(0,false);
     $('options').open=Boolean(['respaldo','ingenieria'].includes(line)||read('modalidad')==='ambas'||read('acceso')||read('frecuencia')!=='Por definir');
   }else{
     set('modalidad',context.modalidad);
   }
   sync();
   $('alternative').hidden=true;
   form.hidden=false;
   return context;
 }
 const context=init();
 // Solo trasladar cantidades e identificadores reconocidos. No hay precios ni datos de contacto en el enlace.
 if(quote && location.hash.startsWith('#lista=')){
   const catalog=new Map([...document.querySelectorAll('#ti-articulos option')].map(el=>[el.value,el.textContent]));
   const chosen=new Map(),parts=location.hash.slice(7).split(',');
   let valid=read('linea')==='suministros'&&parts.length<=catalog.size;
   for(const part of parts){
     const m=/^([a-z0-9-]+):([1-9]\d{0,3})$/.exec(part);
     if(!m||!catalog.has(m[1])||chosen.has(m[1])){valid=false;break}
     chosen.set(m[1],Number(m[2]));
   }
   $('transfer').hidden=false;
   if(valid&&!read('notas')&&!read('alcance')&&!read('especificacion')){
     const units=[...chosen.values()].reduce((a,b)=>a+b,0);
     set('alcance',chosen.size===1?catalog.get(chosen.keys().next().value):chosen.size+' referencias de suministros');
     set('especificacion',units+(units===1?' unidad':' unidades')+' en total');
     f.notas.value=[...chosen].map(([id,n])=>catalog.get(id)+' × '+n).join('\n');
     $('options').open=true;
     $('transfer').textContent='Trajimos tu lista de la tienda. Revisa las cantidades y añade las referencias en los detalles.';
   }else $('transfer').textContent='Revisa la lista antes de enviar. Puedes escribir los artículos y cantidades en los detalles.';
 }
 // Las listas pegadas de una hoja conservan los saltos de fila.
 form.addEventListener('input',event=>{
   const el=event.target;
   if(el.matches('textarea') && el.value.includes('\t')){
     const {selectionStart,selectionEnd}=el;
     el.value=el.value.replace(/\t/g,' ');
     el.setSelectionRange(selectionStart,selectionEnd);
   }
   if(el.matches('textarea'))el.setCustomValidity('');
   sync();
 });
 form.addEventListener('paste',event=>{
   const el=event.target,txt=event.clipboardData?.getData('text/plain');
   if(!txt || !el.matches('textarea'))return;
   if(el.value.length-(el.selectionEnd-el.selectionStart)+txt.replace(/\r\n?/g,'\n').length>el.maxLength){
     event.preventDefault();
     el.setCustomValidity('La lista supera '+el.maxLength+' caracteres. Acórtala o envía el detalle a Comercial por correo.');
     el.reportValidity();
     // El navegador no insertó la lista. Conservar válido el texto anterior.
     el.setCustomValidity('');
   }
 });
 form.addEventListener('change',sync);
 const labels={linea:'Línea de negocio',modalidad:'Modalidad de entrega',alcance:'Alcance',especificacion:'Especificación',sector:'Sector',municipio:'Municipio',departamento:'Departamento',porConfirmar:'Ubicación',volumen:'Galones por entrega',frecuencia:'Frecuencia',acceso:'Acceso',sede:'Sede',fecha:'Fecha deseada',variasSedes:'Varias sedes',notas:'Detalles',empresa:'Empresa',nombre:'Nombre',email:'Correo',telefono:'Teléfono'};
 function payload(){
   const data=Object.fromEntries(Object.keys(labels).filter(included).map(k=>[k,read(k)]));
   if(data.linea!=='acpm')data.modalidad=data.linea;
   if(additional.length)data.adicionales=extraValues();
   data.interes='';
   data.autorizacion=read('autorizacion');
   return data;
 }
 function review(){
   const list=document.createElement('dl');
   registered='';
   summary='';
   for(const [k,label] of Object.entries(labels)){
     if(!included(k))continue;
     const value=read(k);
     // El servidor conserva sus valores de catálogo. La copia del solicitante
     // resume únicamente los datos que aportó, sin inventar tareas pendientes.
     if(!value || (k==='sector'&&value==='otro') ||
        ((k==='volumen'||k==='frecuencia')&&value==='Por definir'))continue;
     const e=f[k],dt=document.createElement('dt'),dd=document.createElement('dd');
     dt.textContent=k==='alcance'?$('requirement').textContent:k==='especificacion'?$('spec').textContent:label;
     if(k==='porConfirmar')dd.textContent='Aún estoy eligiendo la sede';
     else if(k==='modalidad'&&value==='ambas')dd.textContent='ACPM a boca de máquina y a tanque';
     else if(k==='fecha')dd.textContent=value.split('-').reverse().join('/');
     else dd.textContent=e.type==='checkbox'?'Sí':e.type==='select-one'?e.selectedOptions[0].text:value;
     list.append(dt,dd);
     summary+=dt.textContent+': '+dd.textContent+'\n';
   }
   if(channelEnabled() && f.canal.value){
     const dt=document.createElement('dt'),dd=document.createElement('dd');
     dt.textContent='Cómo nos conociste';
     dd.textContent=f.canal.selectedOptions[0].text+
       (f.paginaAnterior.checked?' · Autorizaste incluir la página anterior si está disponible.':'');
     list.append(dt,dd);
   }
   $('summary').replaceChildren(list);
   for(const item of extraValues()){
     const [,scope,,spec]=lines[item.linea];
     const name=additional.find(opt=>opt.value===item.linea).text;
     const heading=document.createElement('h3'), extra=document.createElement('dl');
     heading.textContent=name;
     summary+='\n'+name+'\n';
     for(const [key,label] of Object.entries({alcance:scope,especificacion:spec,sede:'Otra sede o municipio',notas:'Detalles'})){
       if(!item[key])continue;
       const dt=document.createElement('dt'),dd=document.createElement('dd');
       dt.textContent=label;dd.textContent=item[key];
       extra.append(dt,dd);
       summary+=label+': '+item[key]+'\n';
     }
     $('summary').append(heading);
     if(extra.children.length)$('summary').append(extra);
   }
   if(!waitUntil)$('status').textContent='';
   $('copy-status').textContent='';
 }
 function copyText(){
   const status=registered?'Referencia de registro: '+registered:'Copia sin referencia de registro';
   return 'Solicitud de cotización · C.I. Centro\n'+status+'\n\n'+summary+
          '\nContacto comercial: lidercomercial@cicentro.com.co\n';
 }
 // Si se pierde la respuesta, reutilizar la clave de la misma solicitud aun al recargar.
 // En la pestaña solo quedan una huella y una clave temporal, sin los datos del cliente.
 const retryKey='ci.cotizacion.pendiente';
 async function identify(body){
   if(last===body&&key)return;
   let token=crypto.randomUUID();
   try{
     const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(body));
     const digest=Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('');
     const prior=JSON.parse(sessionStorage.getItem(retryKey));
     const elapsed=Date.now()-prior?.time;
     if(prior?.digest===digest && elapsed>=0 && elapsed<86400000 && typeof prior.key==='string')token=prior.key;
     sessionStorage.setItem(retryKey,JSON.stringify({digest,key:token,time:Date.now()}));
   }catch{}
   key=token;last=body;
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
     await identify(body);
     if(active!==controller)return;
     const response=await fetch('/api/solicitudes',{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key,...(f.autorizacion.dataset.aviso?{'X-CI-Aviso':f.autorizacion.dataset.aviso}:{}),...channelHeaders()},body,signal:controller.signal});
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
         413:'La solicitud es demasiado extensa. Reduce el detalle o comparte el listado con Comercial por correo.',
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
     try{sessionStorage.removeItem(retryKey)}catch{}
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
     if(read('modalidad')==='ambas')$('options').open=true;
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
     previous.clear();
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
