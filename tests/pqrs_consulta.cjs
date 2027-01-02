// Verifica textos y datos que vería el cliente sin enviar solicitudes al servidor.
const vm=require('node:vm'),assert=require('node:assert/strict'),fs=require('node:fs');
const page=fs.readFileSync(__dirname+'/../pqrs/index.html','utf8');
const js=page.match(/<script>([\s\S]*?)<\/script>/)[1];
new vm.Script(js);
const id='CIC-20270101-123456AB', code={value:'  '+id.toLowerCase()+'  '},out={},lookup={};
const url='https://cicentro.com.co/pqr/';
const art=page.match(/id="ticket-art"[^>]*href="([^"]+)"/)[1];
const ctx=vm.createContext({code,lookup,out,Blob,atob,q:()=>({getAttribute:()=>art})});
vm.runInContext(js.slice(js.indexOf('async function track()'),js.indexOf('lookup.onclick=track;')),ctx);
vm.runInContext(js.slice(js.indexOf('function receiptPDF('),js.indexOf('function receipt(result)')),ctx);
(async()=>{
  for(const [nombre,dias,cierre,expect] of [
    ['Recibida',15,'','Quedan 15 días'],
    ['En gestión',1,'','mañana'],
    ['En gestión',0,'','hoy'],
    ['En gestión',-1,'','venció'],
    ['Resuelto',0,'2027-01-15 08:00:00','15/01/2027 a las 08:00:00'],
    ['Resuelto',0,'','No hay fecha de cierre registrada']
  ]){
    let request;
    ctx.send=async data=>{request=data;return {id,estado:{nombre,dias,limite:'2027-01-16',cierre}}};
    await ctx.track();
    assert.equal(request.accion,'seguimiento');
    assert.equal(request.radicado,id);
    assert(out.textContent.includes(expect),out.textContent);
    assert.equal(out.textContent.includes('Fecha límite'),nombre!=='Resuelto');
    assert.equal(lookup.disabled,false);
  }
  const pdf=Buffer.from(await ctx.receiptPDF(id,'01/01/2027','12:00:00').arrayBuffer()).toString('latin1');
  assert(pdf.includes('('+id+')') && pdf.includes('('+url+')'));
  const svg=page.match(/<svg id="ticket-sheet"[\s\S]*?<\/svg>/)[0];
  assert(svg.includes('>'+url+'</text>'));
  assert(!pdf.includes('lidercomercial@') && !svg.includes('lidercomercial@'));
  console.log('Seguimiento web, comprobante SVG y PDF correctos.');
})().catch(e=>{console.error(e);process.exitCode=1});
