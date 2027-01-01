const {readFileSync}=require("node:fs"),vm=require("node:vm"),assert=require('node:assert/strict'),crypto=require("node:crypto");
const original=readFileSync(__dirname+'/../pqrs/estable/Codigo.gs','utf8'),iso='iso@cicentro.com.co';
const expected={'Comercial':['lidercomercial'],'Operaciones':['coordinadoradeoperaciones'],'Logística y transporte':['liderlogistica'],'Inventarios':['coordinadorinventarios'],'Facturación y cartera':['contadorageneral','cartera'],'Mantenimiento':['lidermantenimiento'],'Otro':[]};
const choices=JSON.parse(readFileSync(__dirname+'/../pqrs/index.html','utf8').match(/choices\('#areas',(\[.*?\])/)[1].replaceAll("'",'"'));assert.deepEqual(choices,Object.keys(expected));
let rows=[],mails=[],clock='2026-12-31',fail=false,quota=1000,props={areasActivas:'si'};
const h={getLastRow:()=>rows.length,getMaxRows:()=>1000,getSheetId:()=>0,getParent:()=>({getUrl:()=>'private'}),getRange(r,c,n=1,w=1){
 const vals=()=>Array.from({length:n},(_,k)=>Array.from({length:w},(_,j)=>rows[r-1+k]?.[c-1+j]??''));
 return {getDisplayValue:()=>vals()[0][0],getValues:vals,getDisplayValues:vals,setNumberFormat(){return this},setValue(v){rows[r-1][c-1]=v;return this},setValues(a){assert.equal(a[0].length,w);a.forEach((line,i)=>line.forEach((v,j)=>{rows[r-1+i]??=[];rows[r-1+i][c-1+j]=v}));return this},createTextFinder(v){const r1=vals().map((row,i)=>row[0]===v?{getRow:()=>r+i}:null).filter(Boolean);return{matchEntireCell:()=>({findNext:()=>r1[0]||null,findAll:()=>r1})}}}
},getRangeList:a=>({setValue:v=>a.forEach(s=>rows[+s.slice(1)-1][18]=v)})};
const env={console:{log(){},warn(){},error(){}},SpreadsheetApp:{openById:()=>({getSheetByName:()=>h}),flush(){}},PropertiesService:{getScriptProperties:()=>({getProperty:k=>props[k]??null})},LockService:{getScriptLock:()=>({waitLock(){},tryLock(){return true},releaseLock(){}})},Utilities:{formatDate:(d,z,p)=>p.includes('HH')?clock+' 12:00:00':clock,getUuid:crypto.randomUUID},MailApp:{getRemainingDailyQuota:()=>quota,sendEmail(m){if(fail)throw Error('no');mails.push(m)}}};
vm.runInNewContext(original+';globalThis.ops={radicar,reintentar_,seguimiento_,avisar_}',env);const m=env.ops;
const start=()=>{rows=[Array(20).fill('')];mails=[];clock='2026-12-31'};
function fixture(procesos){return{clave:crypto.randomUUID(),procesos:procesos.join('|'),otroProceso:'Comercial, Otro — Logística y transporte',fecha:clock,tipo:'Petición',correo:'local@example.invalid',telefono:'0000000',acepto:'si',descripcion:'TEXTO_PRIVADO',respuesta:'Escrito',medio:'Correo electrónico',solicitante:'prueba',documento:'N/D',razon:'N/D'}}
function verify(msg,areas){const a=[...new Set(areas.flatMap(x=>expected[x]).map(x=>x+'@cicentro.com.co'))].sort();assert(msg);assert.deepEqual(msg.to.split(',').sort(),a.length?a:[iso]);assert.equal(msg.cc,a.length?iso:undefined);assert(!msg.bcc&&!msg.attachments&&!msg.body.includes('TEXTO_PRIVADO')&&!msg.body.includes('local@example.invalid'));}
if(process.argv.includes('--desde-formulario')){
 // Reproducir un POST sintético de Chromium contra el código de producción, sin
 // contactar a Google. Los únicos archivos, filas y correos viven en este proceso.
 start();
 const f=JSON.parse(readFileSync(0,'utf8')),files=[];
 env.Utilities.base64Decode=text=>[...Buffer.from(text,'base64')];
 env.Utilities.newBlob=(bytes,type,name)=>({
  getBytes:()=>bytes,getName:()=>name,
  setName(v){name=v;return this},setContentType(v){type=v;return this}
 });
 env.DriveApp={getFolderById:()=>({createFile(blob){
  files.push(blob);
  return {getUrl:()=>'https://drive.invalid/privado'};
 }})};
 assert.match(f.clave,/^01--[a-f0-9]{32}$/);
 for(const k of ['acepto','correo','telefono','documento','razon']){
  assert(m.radicar({...f,[k]:''}).error,k);
 }
 assert.equal(rows.length,1);assert.equal(mails.length,0);
 const r=m.radicar(f);assert(r.id,r.error);
 assert.equal(m.radicar(f).id,r.id);
 assert.equal(rows.length,2);assert.equal(rows[1].length,20);
 const row=rows[1];
 assert.equal(row[0],r.id);assert.equal(row[3],f.solicitante);
 assert.equal(row[4],f.razon);assert.equal(row[5],f.documento);
 assert.equal(row[6],f.correo);assert.equal(row[7],f.telefono);
 assert.equal(row[12],f.medio==='Otro'?f.otroMedio:f.medio);
 assert.equal(row[13],'Sí');assert.equal(row[17],f.clave);
 assert.equal(row[15],'Recibida');assert.equal(row[16],'Enviada');
 assert.equal(files.length,f.archivo?1:0);
 if(f.archivo){
  assert.equal(files[0].getName(),r.id+'.pdf');
  assert.equal(Buffer.from(files[0].getBytes()).toString('base64'),f.archivo);
  assert.equal(row[14],'https://drive.invalid/privado');
 }else assert.equal(row[14],'');
 const areas=f.procesos.split('|');
 assert.equal(mails.length,1);verify(mails[0],areas);
 clock='2027-01-12';m.seguimiento_();m.seguimiento_();
 assert.equal(mails.length,2);verify(mails[1],areas);
 row[15]='Resuelta';clock='2027-01-13';m.seguimiento_();
 assert.equal(mails.length,2);
 process.stdout.write(JSON.stringify(r));
}else{
for(let bits=1;bits<128;bits++){
 start();const a=choices.filter((_,i)=>bits&1<<i),f=fixture(a);const r=m.radicar(f);assert(r.id,r.error);assert.equal(m.radicar(f).id,r.id);assert.equal(rows.length,2);assert.equal(mails.length,1);verify(mails[0],a);
 for (let d of [1,10,11,12,13,14,15,16,17,18]){
  clock='2027-01-'+String(d).padStart(2,'0');let prev=mails.length;if(d===17)rows[1][15]=' Resuelta ';m.seguimiento_();m.seguimiento_();if(d>=12&&d<17){assert.equal(mails.length,prev+1);verify(mails.at(-1),a);assert.equal(rows[1][18],clock);assert.equal(rows[1][19],'2027-01-15')}else assert.equal(mails.length,prev)
 }
}
console.log("127 combinaciones · radicación e idempotencia · días 1, 10–18 · CC, cierre y deduplicación OK");
start();fail=true;const a=['Comercial','Logística y transporte'];m.radicar(fixture(a));assert.equal(rows[1][16],'Pendiente');fail=false;m.reintentar_();assert.equal(rows[1][16],'Enviada');verify(mails[0],a);clock='2027-01-12';quota=2;assert.throws(m.seguimiento_);assert(!rows[1][18]);quota=1000;m.seguimiento_();verify(mails[1],a);
start();for(let i=0;i<251;i++)m.radicar(fixture(['Comercial']));m.radicar(fixture(['Operaciones']));clock='2027-01-12';mails=[];m.seguimiento_();assert.equal(mails.length,3);verify(mails[0],['Comercial']);verify(mails[1],['Comercial']);verify(mails[2],['Operaciones']);assert(!mails[0].body.includes(rows[252][0]));console.log('Cuota, reintentos, lotes de 250, separación OK');
start();fail=true;m.radicar(fixture(['Comercial']));rows[1][15]='Resuelto';fail=false;m.reintentar_();assert.equal(mails.length,0);assert.equal(rows[1][16],'Cerrada');
for(const status of ['Resuelto',' Resuelta ',' RESUELTO ','resuelta','resuelto']){
 start();fail=true;m.radicar(fixture(['Comercial']));m.radicar(fixture(['Logística y transporte']));rows[1][15]=status;fail=false;quota=0;m.reintentar_();assert.equal(rows[1][16],'Cerrada');assert.equal(rows[2][16],'Pendiente');assert.equal(mails.length,0);quota=100;m.reintentar_();m.reintentar_();verify(mails[0],['Logística y transporte']);assert.equal(mails.length,1);assert.equal(rows[2][16],'Enviada');clock='2027-01-12';m.seguimiento_();m.seguimiento_();assert.equal(mails.length,2);verify(mails[1],['Logística y transporte']);assert.equal(rows[1][18],'')
}
console.log('5 estados de cierre antes del reintento, con cuota y sin cuota, pasan. El caso abierto sigue su flujo.');
}
