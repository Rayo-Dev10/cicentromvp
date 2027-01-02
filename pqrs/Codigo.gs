/*
C.I. Centro S.A.S. | Radicación pública y seguimiento de PQRS, versión 4.
Contrato de compatibilidad. Apps Script V8, archivo index.html en minúsculas, ejecución institucional.
La web pública solo usa radicar, doGet y doPost. Los comandos del editor verifican identidad y
ejecutor antes de operar. Las columnas A:T de PQRS conservan significado y orden. U registra una
huella del envío, sin exponer el contenido en el comprobante. La clave aleatoria de R identifica
un intento. No compartirla ni publicarla en la URL. Si cambia el contenido o falta la huella de un
caso antiguo, conservar el original y responder con advertencia. La fecha proviene de la columna B.
Actualizar con INSTALAR_SISTEMA en el proyecto existente. Solo una instalación independiente y vacía
usa CREAR_SISTEMA_NUEVO. El acceso al registro y los adjuntos sigue restringido en Google Drive.
La notificación inicial, sus reintentos y los recordatorios se envían a los líderes de los procesos seleccionados, con ISO en copia visible (CC). El aviso inicial es inmediato y los recordatorios comienzan el día 12 calendario. Si no hay líder asignado (Otro), o SOLO_PRUEBAS está activo, el destinatario es únicamente ISO. Las rutas se definen exclusivamente en CONFIG.areas, sin usar propiedades ruta.* antiguas. No enviar datos personales ni adjuntos; el enlace al registro no concede permisos.
*/
const CONFIG={
 "cuenta": "analistadata@cicentro.com.co",
 "alertas": [
  "iso@cicentro.com.co"
 ],
 "areas": {
  "Comercial": [
   "lidercomercial@cicentro.com.co"
  ],
  "Operaciones": [
   "coordinadoradeoperaciones@cicentro.com.co"
  ],
  "Logística y transporte": [
   "liderlogistica@cicentro.com.co"
  ],
  "Inventarios": [
   "coordinadorinventarios@cicentro.com.co"
  ],
  "Facturación y cartera": [
   "contadorageneral@cicentro.com.co",
   "cartera@cicentro.com.co"
  ],
  "Mantenimiento": [
   "lidermantenimiento@cicentro.com.co"
  ],
  "Otro": []
 }
};
const COLUMNAS=['Radicado','Fecha Colombia','Tipo','Solicitante','Nombre o razón social','Documento','Correo','Teléfono','Procesos','Fecha del hecho','Descripción','Respuesta esperada','Medio','Autorización','Evidencia','Estado','Alerta','Clave de envío','Último aviso','Día 15','Huella de solicitud'];
const ZONA='America/Bogota',PROCESOS=Object.keys(CONFIG.areas);
function admin_(){
 if(Session.getActiveUser().getEmail().toLowerCase()!==CONFIG.cuenta||Session.getEffectiveUser().getEmail().toLowerCase()!==CONFIG.cuenta)throw Error('Ejecute desde el editor con la cuenta institucional configurada.');
}
function INSTALAR_SISTEMA(){configurar_(false)}
function CREAR_SISTEMA_NUEVO(){configurar_(true)}
function configurar_(nuevo){
 admin_();
 const l=LockService.getScriptLock();l.waitLock(20000);
 try{
 const p=PropertiesService.getScriptProperties(),libro=p.getProperty('libro'),carpeta=p.getProperty('carpeta');
 if(Boolean(libro)!==Boolean(carpeta))throw Error('Falta uno de los dos vínculos. Revise las propiedades libro y carpeta antes de continuar.');
 if(!libro&&!nuevo)throw Error('La instalación existente requiere libro y carpeta. Para una instalación independiente use CREAR_SISTEMA_NUEVO.');
 if(libro&&nuevo)throw Error('Ya hay recursos vinculados. Use INSTALAR_SISTEMA.');
 if(libro){
  const objetos=[DriveApp.getFileById(libro),DriveApp.getFolderById(carpeta)];
  if(objetos.some(o=>o.isTrashed()||!o.getOwner()||o.getOwner().getEmail().toLowerCase()!==CONFIG.cuenta))throw Error('Revise propiedad y papelera de los recursos existentes. No se migraron datos.');
 }
 destinos_(PROCESOS,true);
 instalar_();
 if(p.getProperty('areasActivas')===null)p.setProperty('areasActivas','si');
 console.log('Envío por áreas '+(activo_()?'activo':'en prueba'));
 }finally{l.releaseLock()}
}
function VER_UBICACION(){admin_();ubicacion_()}
function REVISAR_VENCIMIENTOS(){admin_();seguimiento_()}
function PROBAR_CORREOS(){admin_();enviar_(destinos_([]),'Prueba interna | C.I. Centro PQRS','Prueba de correo. Verifique recepción en el buzón de ISO.');}
function PROBAR_RUTA_COMERCIAL(){
 admin_();
 if(!activo_())throw Error('Primero confirme la ruta comercial y ejecute ACTIVAR_AREAS.');
 enviar_(destinos_(['Comercial']),'Prueba de ruta comercial | C.I. Centro PQRS','Prueba controlada. No se creó un radicado. Confirme la recepción con el responsable del canal.');
}
function VER_RUTAS(){
 admin_();
 console.log('Áreas activas: '+activo_());
 for(const a of PROCESOS)console.log(a+' => Aviso inicial y seguimiento: '+destinos_([a]).join(', '));
}
function VERIFICAR_SISTEMA(){
 admin_();
 const h=hoja_();
 if(!h||!esquema_(h))throw Error('Revise la estructura esperada A:U del registro.');
 const t=ScriptApp.getProjectTriggers();
 for(const a of ['reintentar_','seguimiento_']){
  const n=t.filter(x=>x.getHandlerFunction()===a&&x.getEventType()===ScriptApp.EventType.CLOCK).length;
  if(n!==1)throw Error('Revise los activadores de '+a+'. Se esperaba uno y se encontraron '+n);
 }
 console.log('Propietario esperado: '+CONFIG.cuenta+' | Cuota diaria disponible: '+MailApp.getRemainingDailyQuota());
 ubicacion_();VER_RUTAS();
 if(!activo_())console.warn('SOLO_PRUEBAS está activo. Ejecute ACTIVAR_AREAS para habilitar los avisos y recordatorios por área.');
}
function esquema_(h){
 return h.getMaxColumns()>=21 && h.getRange(1,1,1,21).getDisplayValues()[0].every((v,i)=>v===COLUMNAS[i]);
}
function ACTIVAR_AREAS(){admin_();destinos_(PROCESOS,true);PropertiesService.getScriptProperties().setProperty('areasActivas','si');VER_RUTAS()}
function SOLO_PRUEBAS(){admin_();PropertiesService.getScriptProperties().setProperty('areasActivas','no');VER_RUTAS()}
function activo_(){return PropertiesService.getScriptProperties().getProperty('areasActivas')!=='no'}
function destinos_(areas=[],activo=activo_()){
 const lista=[...CONFIG.alertas];
 if(activo)for(const a of areas)if(PROCESOS.includes(a))lista.push(...CONFIG.areas[a]);
 const unicos=[...new Set(lista.join(',').split(',').map(s=>s.trim().toLowerCase()).filter(Boolean))];
 if(!unicos.length||unicos.length>50||unicos.some(x=>!(/^[^@\s,]+@[^@\s,]+\.[^@\s,]+$/.test(x))))throw Error('Revise CONFIG');
 return unicos;
}
function ruta_(texto){
 return String(texto).split(' — ')[0].split(', ').filter(a=>PROCESOS.includes(a));
}
function enviar_(lista,asunto,cuerpo){
 if(MailApp.getRemainingDailyQuota()<lista.length)throw Error('Cuota insuficiente');
 const mensaje={to:lista[0],subject:asunto,body:cuerpo,name:'C.I. Centro | PQRS'};
 if(lista.length>1){mensaje.to=lista.slice(1).join(',');mensaje.cc=lista[0]}
 MailApp.sendEmail(mensaje);
}
function instalar_(){
  const p=PropertiesService.getScriptProperties();
  const destinos=destinos_();
  if(!destinos.length) throw Error('Configure ALERTAS');
  if(!p.getProperty('libro')){
    const libro=SpreadsheetApp.create('C.I. Centro | Registro privado PQRS');
    libro.setSpreadsheetTimeZone(ZONA);
    const h=libro.getSheets()[0].setName('PQRS');
    h.appendRow(COLUMNAS.slice(0,18));
    h.setFrozenRows(1);
    h.getRange('A1:R1').setBackground('#231e5c').setFontColor('white').setFontWeight('bold');
    h.setColumnWidths(1,18,185);
    h.setColumnWidths(11,2,340);
    const dir=DriveApp.createFolder('C.I. Centro | Evidencias PQRS');p.setProperties({libro:libro.getId(),carpeta:dir.getId()});
  }

  const h=hoja_();
  if(!h||h.getMaxColumns()<18||h.getRange(1,1,1,18).getDisplayValues()[0].some((v,i)=>v!==COLUMNAS[i]))throw Error('Verifique los encabezados A:R de la hoja PQRS original.');
  const max=h.getMaxColumns();
  if(max<21)h.insertColumnsAfter(max,21-max);
  const t=h.getRange('S1:U1'),names=t.getDisplayValues()[0];
  for(let i=0;i<3;i++){
    if(names[i]===COLUMNAS[18+i])continue;
    if(names[i]||!h.getRange(1,19+i,h.getLastRow(),1).isBlank())throw Error('Las columnas S, T y U deben estar libres o tener sus encabezados de PQRS. Se preservaron los datos.');
  }
  t.setValues([COLUMNAS.slice(18)]).setBackground('#231e5c').setFontColor('white');
  SpreadsheetApp.flush();
  if(!esquema_(h))throw Error('Revise la hoja actualizada antes de habilitar el canal.');
  if(!ScriptApp.getProjectTriggers().some(t=>t.getHandlerFunction()==='reintentar_'))
    ScriptApp.newTrigger('reintentar_').timeBased().everyMinutes(15).create();
  h.getRange('P2:P').setDataValidation(SpreadsheetApp.newDataValidation().requireValueInList(['Recibida','En gestión','Resuelto'],true).setAllowInvalid(false).build());
  if(!ScriptApp.getProjectTriggers().some(t=>t.getHandlerFunction()==='seguimiento_'))
    ScriptApp.newTrigger('seguimiento_').timeBased().everyDays(1).atHour(8).inTimezone(ZONA).create();
  ubicacion_();
  console.log(hoja_().getParent().getUrl()+' | '+destinos.join(', ')+' | Cuota disponible: '+MailApp.getRemainingDailyQuota());
}
function hoja_(){return SpreadsheetApp.openById(PropertiesService.getScriptProperties().getProperty('libro')).getSheetByName('PQRS')}
function doGet(){
  return HtmlService.createHtmlOutputFromFile('index').setTitle('PQRS | C.I. Centro Combustibles').addMetaTag('viewport','width=device-width, initial-scale=1');
}
function ACTIVAR_CIERRES(){
 admin_();
 const h=hoja_(),b=h.getParent(),titulo='Fecha y hora de resolución (Colombia)';
 if(h.getRange('P1').getValue()!=='Estado')throw Error('Revise P');
 if(h.getMaxColumns()<22)h.insertColumnsAfter(h.getMaxColumns(),22-h.getMaxColumns());
 const v=h.getRange('V1');
 if(v.getValue()!==titulo&&!h.getRange('V:V').isBlank())throw Error('V ocupada');
 v.setValue(titulo).setBackground('#231e5c').setFontColor('white').setFontWeight('bold');
 h.setColumnWidth(22,270);
 if(!ScriptApp.getProjectTriggers().some(t=>t.getHandlerFunction()==='cierrePQRS_'&&t.getTriggerSourceId()===b.getId()))ScriptApp.newTrigger('cierrePQRS_').forSpreadsheet(b).onEdit().create();
 console.log('Registro automático de cierres activo en V');
}
function cierrePQRS_(e){
 const a=e.range,h=a.getSheet(),momento=Utilities.formatDate(new Date(),ZONA,'yyyy-MM-dd HH:mm:ss');
 if(a.getColumn()>16||a.getLastColumn()<16||h.getName()!=='PQRS'||h.getParent().getId()!==PropertiesService.getScriptProperties().getProperty('libro'))return;
 const lock=LockService.getScriptLock();
 lock.waitLock(30000);
 try{
  const fin=Math.min(a.getLastRow(),h.getLastRow()),cerrado=v=>/^resuelt[oa]$/i.test(String(v).trim());
  for(let i=Math.max(a.getRow(),2);i<=fin;i++){
   if(!/^CIC-\d{8}-[A-F0-9]{8}$/.test(h.getRange(i,1).getValue()))continue;
   const v=h.getRange(i,22),estado=h.getRange(i,16).getValue();
   if(!cerrado(estado)){if(!v.isBlank())v.clearContent();continue}
   if(v.isBlank()&&!(a.getNumRows()===1&&cerrado(e.oldValue)))v.setNumberFormat('@').setValue(momento);
  }
  SpreadsheetApp.flush();
 }finally{lock.releaseLock()}
}
function fechaCierre_(h,r){
 const v=h.getMaxColumns()>=22?h.getRange(r,22).getValue():'';
 return /^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$/.test(v)?v:'';
}
function rastrear_(codigo){
 const id=String(codigo||'').trim().toUpperCase(),falta={error:'Sin coincidencia',estado:'ausente'};
 if(!/^CIC-\d{8}-[A-F0-9]{8}$/.test(id))return falta;
 try{
  const h=hoja_(),n=h.getLastRow();
  if(n<2)return falta;
  const encontrado=h.getRange(2,1,n-1,1).createTextFinder(id).matchEntireCell(true).findNext();
  if(!encontrado)return falta;
  const r=encontrado.getRow(),fecha=v=>v instanceof Date?Utilities.formatDate(v,ZONA,'yyyy-MM-dd'):String(v||'').slice(0,10);
  const inicio=fecha(h.getRange(r,2).getValue()),limite=fecha(h.getRange(r,20).getValue())||sumar_(inicio,15);
  const hoy=fecha(new Date()),dias=(Date.parse(limite)-Date.parse(hoy))/86400000;
  const estado=String(h.getRange(r,16).getValue()).trim().toLowerCase();
  const nombre=new Map([['recibida','Recibida'],['en gestión','En gestión'],['en gestion','En gestión'],['resuelto','Resuelto'],['resuelta','Resuelto']]).get(estado);
  if(!nombre||!Number.isInteger(dias)||!/^\d{4}-\d\d-\d\d$/.test(limite)||new Date(limite).toISOString().slice(0,10)!==limite||h.getRange(r,1).getValue()!==id)throw Error();
  return {id,estado:{nombre,limite,dias,cierre:nombre==='Resuelto'?fechaCierre_(h,r):''}};
 }catch(e){return {error:'Consulta no disponible'};}
}
function radicar(f){
  if(f&&f.accion==="seguimiento")return rastrear_(f.radicado);
  try{
    if(!f||typeof f!=='object')throw Error('PQRS: Solicitud ilegible.');
    if(f.accion==='consultar')return consultar_(f.clave);
    return guardar_(f);
  }catch(e){
    if(String(e.message).startsWith('PQRS: '))return {error:e.message.slice(6),estado:'invalido'};
    console.error('Error de registro: '+e.name);return {error:'No pudimos confirmar la radicación. Reintenta sin recargar la página.'};
  }
}
function doPost(e){
  let result;
  try{result=radicar(JSON.parse(e.postData.contents))}catch(err){result={error:'Solicitud ilegible.'}}
  return ContentService.createTextOutput(JSON.stringify(result)).setMimeType(ContentService.MimeType.JSON);
}
function validarClave_(clave){
 if(typeof clave!=='string'||!(/^(?:[a-f0-9]{36}|[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12})$/).test(clave))throw Error('PQRS: Identificador de envío inválido.');
}
function consultar_(clave){
 validarClave_(clave);
 const l=LockService.getScriptLock();
 l.waitLock(25000);
 try{
   const h=hoja_();
   const c=h.getRange(1,18,h.getLastRow(),1).createTextFinder(clave).matchEntireCell(true).findNext();
   return c?comprobante_(h,c.getRow()):{estado:'ausente',error:'No encontramos un registro confirmado con esta clave. Puedes continuar con tu solicitud.'};
 }finally{l.releaseLock()}
}
function comprobante_(h,r,huella){
 const a=h.getRange(r,1,1,2).getValues()[0],fecha=a[1] instanceof Date?Utilities.formatDate(a[1],ZONA,'yyyy-MM-dd HH:mm:ss'):String(a[1]);
 const respuesta={id:String(a[0]),fecha};
 if(huella && h.getRange(r,21).getDisplayValue()!==huella)respuesta.cambio=true;
 return respuesta;
}
function resumen_(value){
 const sha=Utilities.DigestAlgorithm.SHA_256;
 const hash=typeof value==='string'?Utilities.computeDigest(sha,value,Utilities.Charset.UTF_8):Utilities.computeDigest(sha,value);
 return Utilities.base64EncodeWebSafe(hash);
}
function guardar_(f){
  function campo(k,n=180){
    const s=typeof f[k]==='string'?f[k].trim():'';
    if(!s||s.length>n){
      const labels={tipo:'tipo de solicitud',procesos:'áreas',otroProceso:'otra área',otroMedio:'medio de contacto',razon:'razón social',descripcion:'descripción',respuesta:'respuesta esperada',telefono:'teléfono'};
      throw Error('PQRS: Revisa el campo «'+(labels[k]||k)+'».');
    }
    return s;
  }
  function opcional(k,n=180){return f[k]?campo(k,n):''}
  const clave=campo('clave',40),tipo=campo('tipo'),correo=opcional('correo'),tel=opcional('telefono',25),fecha=campo('fecha');
  const procesos=[...new Set(campo('procesos',200).split('|'))],medio=campo('medio');
  const ahora=new Date(),dia=Utilities.formatDate(ahora,ZONA,'yyyy-MM-dd');
  if(f.web)throw Error('PQRS: Solicitud bloqueada. Desactive el autocompletado y reintente.');
  if(f.acepto!=='si')throw Error('PQRS: Marque la autorización de datos personales.');
  validarClave_(clave);
  if(!['Petición','Queja','Reclamo','Sugerencia','Felicitación'].includes(tipo))throw Error('PQRS: Seleccione el tipo de solicitud.');
  if(!['Correo electrónico','Llamada telefónica','Otro'].includes(medio))throw Error('PQRS: Seleccione el medio de respuesta.');
  if(procesos.some(p=>!PROCESOS.includes(p)))throw Error('PQRS: Revise los procesos seleccionados.');
  if((medio==='Correo electrónico'||correo)&&!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(correo))throw Error('PQRS: Revise el correo electrónico y su dominio.');
  if((medio==='Llamada telefónica'||tel)&&(!/^[+() 0-9-]{7,25}$/.test(tel)||tel.replace(/\D/g,'').length<7))throw Error('PQRS: Ingrese un teléfono de al menos siete dígitos.');
  if(!/^\d{4}-\d\d-\d\d$/.test(fecha)||isNaN(Date.parse(fecha))||new Date(fecha).toISOString().slice(0,10)!==fecha)throw Error('PQRS: Seleccione una fecha válida en el calendario.');
  if(fecha>dia)throw Error('PQRS: La fecha de la situación supera la fecha de hoy en Colombia ('+dia+').');
  const empresa=f.representa==='si';
  const datos=[tipo,campo('solicitante'),empresa?campo('razon'):opcional('razon'),opcional('documento',40),correo,tel,
    procesos.join(', ')+(procesos.includes('Otro')?' — '+campo('otroProceso'):''),
    fecha,campo('descripcion',5000),campo('respuesta',3000),medio==='Otro'?'Otro — '+campo('otroMedio'):medio,'Sí'];
  let b=null;
  if(f.archivo){
    if(typeof f.archivo!=='string'||f.archivo.length>13981016)throw Error('PQRS: El adjunto supera el límite permitido.');
    b=Utilities.newBlob(Utilities.base64Decode(f.archivo),'application/octet-stream','archivo');
  }
  let ext='',adjunto='';
  if(b&&b.getName&&b.getName()){
    const bytes=b.getBytes();
    if(bytes.length>10485760)throw Error('PQRS: El archivo supera 10 MB.');
    const sig=bytes.slice(0,8).map(v=>(v&255).toString(16).padStart(2,'0')).join('');
    ext=sig.startsWith('255044462d')?'pdf':sig.startsWith('ffd8ff')?'jpg':sig==='89504e470d0a1a0a'?'png':'';
    if(!ext)throw Error('PQRS: Adjunte un PDF, JPG o PNG válido.');
    adjunto=resumen_(bytes);
  }else if(f.conArchivo==='si')throw Error('PQRS: El adjunto no llegó. Vuelva a seleccionarlo.');
  const huella=resumen_(JSON.stringify([datos,adjunto]));
  const l=LockService.getScriptLock();
  l.waitLock(25000);
  try{
    const h=hoja_(),n=h.getLastRow();
    if(!esquema_(h))throw Error('Esquema sin actualizar');
    const previa=h.getRange(1,18,n,1).createTextFinder(clave).matchEntireCell(true).findNext();
    if(previa)return comprobante_(h,previa.getRow(),huella);
    const id='CIC-'+dia.replace(/-/g,'')+'-'+Utilities.getUuid().slice(0,8).toUpperCase();
    let url='';
    if(ext){
      b.setContentType(ext==='pdf'?'application/pdf':ext==='jpg'?'image/jpeg':'image/png');
      url=DriveApp.getFolderById(PropertiesService.getScriptProperties().getProperty('carpeta')).createFile(b.setName(id+'.'+ext)).getUrl();
    }
    if(n>=h.getMaxRows()){h.insertRowsAfter(n,100);h.getRange(n+1,16,100,1).setDataValidation(h.getRange('P2').getDataValidation())}
    const fila=[id,Utilities.formatDate(ahora,ZONA,'yyyy-MM-dd HH:mm:ss'),...datos,url,'Recibida','Pendiente',clave,'',sumar_(dia,15),huella];
    h.getRange(n+1,1,1,21).setNumberFormat('@').setValues([fila.map(v=>/^[=+@-]/.test(v)?"'"+v:v)]);
    SpreadsheetApp.flush();
    avisar_(h,n+1,id,tipo);
    return {id,fecha:fila[1]};
  }finally{l.releaseLock()}
}
function avisar_(h,r,id,tipo){
  try{
    enviar_(destinos_(ruta_(h.getRange(r,9).getDisplayValue())),'Nueva PQRS | '+id+' | '+tipo,
      'Se registró una solicitud en C.I. Centro Combustibles. Consulte el registro privado:\n'+h.getParent().getUrl()+'#gid='+h.getSheetId()+'&range=A'+r);
    h.getRange(r,17).setValue('Enviada');
    SpreadsheetApp.flush();
  }catch(e){console.error('Alerta pendiente '+id)}
}
function reintentar_(){
  const l=LockService.getScriptLock();
  if(!l.tryLock(1000))return;
  try{
    const h=hoja_();
    const pendientes=h.getRange(1,17,h.getLastRow(),1).createTextFinder('Pendiente').matchEntireCell(true).findAll();
    for(const c of pendientes.slice(0,10)){
      if(MailApp.getRemainingDailyQuota()<destinos_().length)break;
      const r=c.getRow(),a=h.getRange(r,1,1,3).getDisplayValues()[0];
      if(resuelto_(h.getRange(r,16).getDisplayValue())){h.getRange(r,17).setValue('Cerrada');continue}
      avisar_(h,r,a[0],a[2]);
    }
  }finally{l.releaseLock()}
}

function ubicacion_(){
  const p=PropertiesService.getScriptProperties(),id=p.getProperty('libro'),dir=p.getProperty('carpeta');
  console.log('Registro: '+(id?SpreadsheetApp.openById(id).getUrl():'Sin instalar'));
  console.log('Soportes: '+(dir?DriveApp.getFolderById(dir).getUrl():'Sin instalar'));
  console.log('Aplicación: '+ScriptApp.getService().getUrl());
}
function sumar_(dia,n){
  return new Date(Date.parse(dia)+n*86400000).toISOString().slice(0,10);
}
function resuelto_(estado){return ['resuelto','resuelta'].includes(String(estado).trim().toLowerCase())}
function aviso_(inicio,hoy,estado,ultimo){
  if(resuelto_(estado)||ultimo===hoy)return false;
  const dias=(Date.parse(hoy)-Date.parse(inicio))/86400000;
  return dias>=12;
}
function seguimiento_(){
 const lock=LockService.getScriptLock();lock.waitLock(25000);
 try{
  const h=hoja_(),n=h.getLastRow(),hoy=Utilities.formatDate(new Date(),ZONA,'yyyy-MM-dd');
  if(n<2)return;
  const fecha=v=>v instanceof Date?Utilities.formatDate(v,ZONA,'yyyy-MM-dd'):String(v).slice(0,10);
  const grupos=new Map(),activo=activo_();
  h.getRange(2,1,n-1,20).getValues().forEach((a,i)=>{
   if(!a[0])return;
   const inicio=fecha(a[1]),r=i+2;
   if(!/^\d{4}-\d\d-\d\d$/.test(inicio)||isNaN(Date.parse(inicio))){console.warn('Revise B'+r);return}
   const limite=sumar_(inicio,15);
   if(fecha(a[19])!==limite)h.getRange(r,20).setNumberFormat('@').setValue(limite);
   if(!aviso_(inicio,hoy,a[15],fecha(a[18])))return;
   const d=(Date.parse(limite)-Date.parse(hoy))/86400000;
   const ruta=destinos_(ruta_(a[8]).sort(),activo).join(',');
   if(!grupos.has(ruta))grupos.set(ruta,[]);
   grupos.get(ruta).push({r,texto:a[0]+' | '+limite+' | '+(d>0?'Faltan '+d+' día(s)':d===0?'Hoy se cumplen 15 días':'Excede en '+(-d)+' día(s)')});
  });
  let fallos=0;
  for(const [ruta,filas] of grupos){
   for(let j=0;j<filas.length;j+=250){
    const lote=filas.slice(j,j+250);
    try{
     enviar_(ruta.split(','),'C.I. Centro | Seguimiento de '+lote.length+' PQRS',
      'Plazo interno de 15 días calendario. Marque Resuelto tras responder.\n'+h.getParent().getUrl()+'\n'+lote.map(a=>a.texto).join('\n'));
     h.getRangeList(lote.map(a=>'S'+a.r)).setValue(hoy);SpreadsheetApp.flush();
    }catch(e){fallos++}
   }
  }
  if(fallos)throw Error('Lotes de seguimiento pendientes: '+fallos+'. Revise cuota y ejecute REVISAR_VENCIMIENTOS.');
 }finally{lock.releaseLock()}
}
