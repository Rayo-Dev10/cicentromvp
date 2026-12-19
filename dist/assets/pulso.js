(() => {
 'use strict';
 const root = document.querySelector('.pud');
 if (!root) return;
 const el = id => root.querySelector('#pud-' + id);
 const period=el('period'), front=el('front'), target=el('target'), query=el('query'), modal=el('detail');
 const names = {'EX-04':'Máquina EX-04','EX-12':'Máquina EX-12','TK-02':'Tanque TK-02'};
 const records = [
  [1,'08:40','EX-04',110,37,97,'07:05'],
  [1,'09:10','EX-12',130,37,98,'07:05'],
  [2,'11:30','TK-02',360,38,99,'09:20'],
  [2,'15:20','EX-04',95,39,100,'13:30'],
  [3,'08:15','EX-04',90,40,101,'06:45'],
  [3,'09:05','EX-12',145,40,102,'06:45'],
  [3,'14:30','TK-02',400,41,103,'12:40'],
  [4,'10:20','EX-12',160,42,104,'08:50'],
  [5,'11:45','TK-02',320,43,105,'10:00'],
  [6,'12:05','EX-04',120,44,106,'10:15'],
  [6,'12:45','EX-12',130,44,107,'10:15'],
  [7,'15:40','TK-02',450,45,108,'13:20']
 ].map(([d,time,key,gal,r,t,start])=>({day:String(d),date:'0'+d+'/06/2026',time,key,dest:names[key],site:key==='TK-02'?'Sur':'Norte',gal,rem:'R-'+r,id:'T-'+t,start}));
 const num = value=>value.toLocaleString('es-CO',{minimumFractionDigits:2,maximumFractionDigits:2,useGrouping:'always'});
 const sum = rows=>rows.reduce((v,r)=>v+r.gal,0);
 const unique=(rows,key)=>Array.from(new Set(rows.map(r=>r[key])));
 const filterDay=()=>records.filter(r=>period.value==='week'||r.day===period.value);
 const filterFront=()=>filterDay().filter(r=>!front.value||front.value===r.site);
 const options=(ctrl,list,defaultText)=>{
  const old=ctrl.value;
  ctrl.replaceChildren(new Option(defaultText,''),...list.map(k=>new Option(names[k]||k,k)));
  if(list.includes(old))ctrl.value=old;
 };
 function refresh(){
  options(front,unique(filterDay(),'site'),'Todos los frentes');
  options(target,unique(filterFront(),'key'),'Todos los destinos');
  render();
 }
 let shown=[],cut='';
 function render(){
  const input=query.value.trim().toUpperCase();
  const base=filterFront().filter(r=>r.id.includes(input)||r.rem.includes(input));
  shown=base.filter(r=>!target.value||target.value===r.key);
  cut=(period.value==='week'?'07':'0'+period.value)+'/06/2026 · 23:59 COT';
  const n=shown.length, m=unique(shown,'rem').length;
  el('total').innerHTML='<strong>'+num(sum(shown))+' <span>gal</span></strong>'+n+(n===1?' entrega':' entregas')+' · '+m+(m===1?' remisión':' remisiones');
  el('cut').textContent='Corte '+cut;
  const bars=unique(base,'key').map(key=>({key,value:sum(base.filter(r=>r.key===key))})).sort((a,b)=>b.value-a.value);
  el('chart').innerHTML=bars.map(({key,value})=>`<button type="button" data-bar="${key}" aria-pressed="${key===target.value}"><span>${names[key]}</span><i><b style="width:${value/bars[0].value*100}%"></b></i><span>${num(value)}</span></button>`).join('')||'Sin datos';
  el('chart').previousElementSibling.textContent=target.value?'Comparativo de destinos antes del filtro. Pulsa la barra activa para quitarlo.':'Selecciona una barra para filtrar por destino.';
  el('list').innerHTML=shown.map(r=>`<tr><td data-label="Fecha y hora">${r.date} · ${r.time}</td><td data-label="Frente">${r.site}</td><td data-label="Destino">${r.dest}</td><td data-label="Galones"><strong>${num(r.gal)}</strong></td><td data-label="Remisión">${r.rem}</td><td data-label="Tirilla"><button type="button" data-open="${r.id}" aria-label="Abrir tirilla ${r.id}">${r.id}</button></td></tr>`).join('');
  el('empty').hidden=!!n;
  el('list').closest('table').hidden=!n;
  el('export').disabled=!n;
  el('file').textContent='';
 }
 function detail(id){
  const r=records.find(row=>row.id===id);
  if(!r)return;
  const group=records.filter(row=>row.rem===r.rem);
  el('content').innerHTML=`<h2 id="pud-ticket">Tirilla ${r.id}</h2><p>Proyecto Ejemplo · ${r.date} · Hora de Colombia</p>
   <div class="pud-volume">${num(r.gal)} gal <small>${r.dest}</small></div>
   <h3>Ruta simulada</h3>
   <ol><li><strong>${r.start}</strong> Despacho desde la base</li><li>Frente ${r.site}</li><li><strong>${r.time}</strong> Entrega a ${r.dest.toLowerCase()}</li></ol>
   <h3>Remisión completa ${r.rem}</h3>
   <p>Incluye todas sus tirillas, incluso las que queden fuera del filtro.</p>
   ${group.map(row=>`<div class="pud-line"><span>${row.id} · ${row.key}</span><strong>${num(row.gal)} gal</strong></div>`).join('')}
   <div class="pud-line"><strong>Total ${r.rem}</strong><strong>${num(sum(group))} gal</strong></div>
   <p>${r.site==='Sur'?'El volumen corresponde a la descarga al tanque. No mide consumos posteriores.':'La entrega a la máquina no mide el consumo del motor.'}</p>`;
  modal.showModal();
 }
 function simulate(){
  const mode=el('mode').value;
  el('alert').classList.toggle('pud-warn',mode!=='ok');
  el('alert').innerHTML={
   ok:'<strong>Volumen conciliado</strong> T-101 y T-102 suman 235,00 gal. Coinciden con los 235,00 gal de R-40.',
   diff:'<strong>Diferencia de 5,00 gal</strong> R-40 indica 240,00 gal en este ensayo. Las tirillas registran 235,00 gal. Revisa ambos soportes.',
   missing:'<strong>Soporte pendiente</strong> Falta la copia de T-102 por 145,00 gal. Solicita el soporte antes de cerrar R-40. Se conservan los 235,00 gal registrados.'
  }[mode];
 }
 el('export').onclick=()=>{
  if(!shown.length)return;
  const data=[['Escenario','Proyecto','Producto','Periodo','Corte Colombia','Fecha','Hora COT','Frente','Destino','Tirilla','Remisión','Galones'],...shown.map(r=>['Ficticio','Proyecto Ejemplo','ACPM',period.selectedOptions[0].text,cut,r.date,r.time,r.site,r.dest,r.id,r.rem,r.gal.toFixed(2).replace('.',',')])];
  const blob=new Blob(['\uFEFF'+data.map(row=>row.join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'});
  const link=document.createElement('a');
  link.href=URL.createObjectURL(blob);
  link.download='CI-Pulso_Ejemplo_'+(period.value==='week'?'01-07':'0'+period.value)+'_junio_2026.csv';
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(link.href),30000);
  el('file').textContent='CSV generado · '+shown.length+(shown.length===1?' entrega':' entregas')+' · '+num(sum(shown))+' gal';
 };
 period.onchange=front.onchange=refresh;
 target.onchange=query.oninput=render;
 el('mode').onchange=simulate;
 el('print').onclick=()=>window.print();
 root.addEventListener('click',event=>{
  const b=event.target.closest('button');
  if(!b)return;
  if(b.dataset.open)detail(b.dataset.open);
  if(b.dataset.bar){
   const key=b.dataset.bar;
   target.value=target.value===key?'':key;
   render();el('chart').querySelector('[data-bar="'+key+'"]').focus({preventScroll:true});
  }
  if(b.classList.contains('pud-reset')){
   period.value='3';front.value=target.value=query.value='';el('mode').value='ok';refresh();simulate();period.focus();
  }
 });
 refresh();simulate();
 const args=new URLSearchParams(location.search);
 if(args.get('ejemplo')==='T-101')detail('T-101');
 else if(args.get('destino')==='tanque'){front.value='Sur';refresh();target.value='TK-02';render();}
})();
