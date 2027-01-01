// Simulación local. Ninguna función usa Drive, correo o red reales.
const assert=require('node:assert/strict'),crypto=require('node:crypto'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const gs=fs.readFileSync(path.join(__dirname,'..','pqrs','Codigo.gs'),'utf8');
const rows=[],props={},mails=[],triggers=[];
let today='2026-12-30',clock='08:14:00',errorMail=false,files=0,admin=false;
function range(r,c,n=1,w=1){
 if(typeof r==='string'){
  if(r==='S1:U1')return range(1,19,1,3);
  if(r==='P2:P'||r==='P2')return range(2,16);
  throw Error(r);
 }
 const values=()=>Array.from({length:n},(_,i)=>Array.from({length:w},(_,j)=>rows[r-1+i]?.[c-1+j]??''));
 return {
  isBlank:()=>values().flat().every(v=>v===''),
  getValue:()=>values()[0][0],getDisplayValue:()=>values()[0][0],getDisplayValues:values,getValues:values,
  setNumberFormat(){return this},setBackground(){return this},setFontColor(){return this},setDataValidation(){return this},
  setValue(v){rows[r-1][c-1]=v;return this},
  setValues(a){
   assert.equal(a.length,n);assert.equal(a[0].length,w);
   a.forEach((line,i)=>line.forEach((cell,j)=>{rows[r-1+i]??=[];rows[r-1+i][c-1+j]=cell}));
   return this;
  },
  createTextFinder(key){
   const list=values().map((a,i)=>a[0]===key?{getRow:()=>r+i}:null).filter(Boolean);
   return {matchEntireCell:()=>({findNext:()=>list[0]||null,findAll:()=>list})};
  }
 };
}
const owner={isTrashed:()=>false,getOwner:()=>({getEmail:()=>'analistadata@cicentro.com.co'})};
const sheet={
 getLastRow:()=>rows.length,getMaxRows:()=>1000,getMaxColumns:()=>26,getRange:range,
 getRangeList:list=>({setValue:v=>list.forEach(s=>rows[Number(s.substring(1))-1][18]=v)}),
 getParent:()=>({getUrl:()=>'private'}),getSheetId:()=>0
};
const context={
 console:{log(){},warn(){},error(){}},
 PropertiesService:{getScriptProperties:()=>({getProperty:k=>props[k]??null,setProperty:(k,v)=>props[k]=v})},
 DriveApp:{getFileById:()=>owner,getFolderById:()=>({...owner,getUrl:()=>'private',createFile:()=>{files++;return {getUrl:()=>'private'}}})},
 Session:{getActiveUser:()=>({getEmail:()=>admin?'analistadata@cicentro.com.co':''}),getEffectiveUser:()=>owner.getOwner()},
 SpreadsheetApp:{flush(){},openById:()=>({getSheetByName:()=>sheet,getUrl:()=>'private'}),newDataValidation:()=>({requireValueInList(){return this},setAllowInvalid(){return this},build(){}})},
 ScriptApp:{getProjectTriggers:()=>triggers,getService:()=>({getUrl:()=>'private'}),EventType:{CLOCK:'clock'},newTrigger:fn=>({
  timeBased(){return this},everyMinutes(v){assert.equal(v,15);return this},everyDays(v){assert.equal(v,1);return this},atHour(v){assert.equal(v,8);return this},inTimezone(v){assert.equal(v,'America/Bogota');return this},
  create(){triggers.push({getHandlerFunction:()=>fn,getEventType:()=>'clock'})}
 })},
 Utilities:{formatDate:(d,t,p)=>p.includes('HH')?today+' '+clock:today,getUuid:()=>crypto.randomUUID(),
  DigestAlgorithm:{SHA_256:'sha256'},Charset:{UTF_8:'utf8'},computeDigest:(algo,v)=>crypto.createHash(algo).update(typeof v==='string'?v:Buffer.from(v)).digest(),
  base64EncodeWebSafe:b=>Buffer.from(b).toString('base64url'),base64Decode:a=>Buffer.from(a,'base64'),
  newBlob:b=>({getName:()=>true,getBytes:()=>Array.from(b),setContentType(){},setName(){return this}})},
 LockService:{getScriptLock:()=>({tryLock:()=>true,waitLock(){},releaseLock(){}})},
 MailApp:{getRemainingDailyQuota:()=>1000,sendEmail(m){if(errorMail)throw Error('simulado');mails.push(m)}}
};
vm.runInNewContext(gs+'\n;globalThis.m={radicar,INSTALAR_SISTEMA,PROBAR_CORREOS,PROBAR_RUTA_COMERCIAL,VERIFICAR_SISTEMA,ACTIVAR_AREAS,SOLO_PRUEBAS,reintentar_,seguimiento_,COLUMNAS,PROCESOS,destinos_,ruta_,avisar_};',context);
const m=context.m;
assert.throws(m.ACTIVAR_AREAS);assert.throws(m.PROBAR_CORREOS);assert.throws(m.PROBAR_RUTA_COMERCIAL);
admin=true;
assert.throws(m.INSTALAR_SISTEMA,/libro y carpeta/);
props.libro='privado';props.carpeta='privada';
rows.push([...m.COLUMNAS.slice(0,20),'Reservada']);
assert.throws(m.INSTALAR_SISTEMA,/columnas/);
assert.equal(rows[0][20],'Reservada');rows[0].pop();
m.INSTALAR_SISTEMA();m.INSTALAR_SISTEMA();m.VERIFICAR_SISTEMA();
assert.equal(triggers.length,2);assert.equal(rows[0].length,21);
const iso='iso@cicentro.com.co',correo='lidercomercial@cicentro.com.co',operaciones='coordinadoradeoperaciones@cicentro.com.co',centrales=[iso];
const rutas={'Comercial':[correo],'Operaciones':[operaciones],'Logística y transporte':['liderlogistica@cicentro.com.co'],'Inventarios':['coordinadorinventarios@cicentro.com.co'],'Facturación y cartera':['contadorageneral@cicentro.com.co','cartera@cicentro.com.co'],'Mantenimiento':['lidermantenimiento@cicentro.com.co'],'Otro':[]};
for(let mask=0;mask<128;mask++){
 const a=m.PROCESOS.filter((_,i)=>mask&(1<<i)),resultado=Array.from(m.destinos_(m.ruta_(a.join(', ')+' — otro, Comercial')));
 assert.deepEqual(resultado,[iso,...a.flatMap(x=>rutas[x])]);
 const leaders=a.flatMap(x=>rutas[x]);
 rows.push(Array(21).fill(''));rows[rows.length-1][8]=a.join(', ');
 m.avisar_(sheet,rows.length,'CIC-DEMO','Petición');
 const msg=mails.pop();assert.equal(msg.to,leaders.length?leaders.join(','):iso);assert.equal(msg.cc,leaders.length?iso:undefined);assert(!msg.bcc);rows.pop();
}
props['ruta.Comercial']='antiguo@example.invalid';
props['ruta.Operaciones']='operaciones@example.invalid';
assert.deepEqual(Array.from(m.destinos_(['Comercial','Operaciones'])),[iso,correo,operaciones]);
m.SOLO_PRUEBAS();assert.throws(m.PROBAR_RUTA_COMERCIAL);assert.deepEqual(Array.from(m.destinos_(['Comercial'])),centrales);
m.ACTIVAR_AREAS();m.PROBAR_RUTA_COMERCIAL();
const control=mails.pop();assert.equal(control.to,correo);assert.equal(control.cc,iso);assert(!control.bcc);admin=false;
const input={clave:crypto.randomUUID(),tipo:'Petición',procesos:'Comercial|Operaciones',descripcion:'Caso sintético',respuesta:'Confirmación',fecha:today,solicitante:'Prueba',correo:'cliente@example.invalid',medio:'Correo electrónico',acepto:'si',archivo:Buffer.from('%PDF-simulado').toString('base64'),conArchivo:'si'};
const alta=(overrides={})=>m.radicar({...input,clave:crypto.randomUUID(),...overrides});
const consultar=clave=>m.radicar({accion:'consultar',clave});
assert.equal(consultar(input.clave).estado,'ausente');
const saved=m.radicar(input);assert.match(saved.id,/^CIC-/);assert.equal(saved.fecha,'2026-12-30 08:14:00');
assert.equal(mails.length,1);assert.equal(mails[0].to,correo+','+operaciones);assert.equal(mails[0].cc,iso);assert(!mails[0].bcc);assert(!mails[0].body.includes(input.descripcion));
clock='20:15:00';
assert.deepEqual(consultar(input.clave),saved);
assert.deepEqual(m.radicar(input),saved);
assert.equal(m.radicar({...input,descripcion:'Otro texto'}).cambio,true);
assert.equal(m.radicar({...input,archivo:Buffer.from('%PDF-diferente').toString('base64')}).cambio,true);
assert.equal(rows[1][10],input.descripcion);assert.equal(rows.length,2);assert.equal(files,1);assert.equal(mails.length,1);
assert.equal(alta({fecha:'2026-02-31'}).estado,'invalido');
assert.equal(alta({correo:''}).estado,'invalido');
assert.equal(alta({medio:'Llamada telefónica'}).estado,'invalido');
assert.equal(alta({representa:'si'}).estado,'invalido');
assert.equal(alta({medio:'Otro'}).estado,'invalido');
errorMail=true;
const phone=alta({medio:'Llamada telefónica',correo:'',telefono:'5551234567',procesos:'Operaciones'});
assert(phone.id);assert.equal(rows[2][16],'Pendiente');
const other=alta({medio:'Otro',otroMedio:'Canal solicitado',correo:'',representa:'si',razon:'Ejemplo'});
assert(other.id);rows[3][15]=' Resuelto ';
errorMail=false;m.reintentar_();assert.equal(mails.length,2);assert.equal(mails[1].to,operaciones);assert.equal(mails[1].cc,iso);assert(!mails[1].bcc);assert.equal(rows[3][16],'Cerrada');
today='2027-01-10';m.seguimiento_();assert.equal(mails.length,2);
today='2027-01-11';m.seguimiento_();m.seguimiento_();assert.equal(mails.length,4);
assert.equal(mails[2].to,correo+','+operaciones);assert.equal(mails[3].to,operaciones);assert(mails.slice(2).every(x=>x.cc===iso&&!x.bcc));
assert(!mails.slice(2).some(x=>x.body.includes(other.id)));assert.equal(rows[1][19],'2027-01-14');
rows[1][15]='Resuelto';today='2027-01-14';m.seguimiento_();assert.equal(mails.length,5);assert(!mails[4].body.includes(saved.id));
console.log('PQRS OK · actualización, 128 rutas, confirmación, reintentos, tres medios, seguimiento y cierre');
