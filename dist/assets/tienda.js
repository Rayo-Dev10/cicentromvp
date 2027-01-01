(() => {
 const shop=document.querySelector('.ti-shop');
 if(!shop)return;
 const pick=s=>shop.querySelector(s),items=[...shop.querySelectorAll('[data-item]')];
 const cart=pick('aside'),summary=pick('.ti-total'),list=pick('ul'),link=pick('.ti-request'),clear=pick('.ti-clear');
 if(!link||!items.length)return;
 const catalog=pick('.ti-search'),input=pick('[type=search]'),group=pick('select'),jump=pick('.ti-jump');
 const base=link.href.split('#')[0];
 const clean=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
 const qty=item=>item.querySelector('input');
 const label=item=>item.querySelector('h3').textContent;
 function filter(){
   let visible=0;
   for(const row of items){
     row.hidden=!!(group.value&&row.dataset.group!==group.value)||!clean(row.textContent).includes(clean(input.value));
     if(!row.hidden)visible++;
   }
   pick('.ti-message').textContent=visible?(visible===1?'1 artículo':visible+' artículos'):'No hay coincidencias. Elige otra familia o cambia el texto de búsqueda.';
 }
 function update(){
   const selected=[];
   let units=0,invalid=false;
   list.replaceChildren();
   for(const item of items){
     const field=qty(item),n=field.valueAsNumber;
     const ok=Number.isInteger(n)&&n>=0&&n<=9999;
     item.querySelector('[data-step="-1"]').disabled=ok&&n===0;
     item.querySelector('[data-step="1"]').disabled=ok&&n===9999;
     field.setAttribute('aria-invalid',String(!ok));
     item.toggleAttribute('data-chosen',ok&&n>0);
     if(!ok){invalid=true;continue}
     if(!n)continue;
     selected.push(item.dataset.item+':'+n);units+=n;
     const line=document.createElement('li'),del=document.createElement('button');
     line.textContent=label(item)+' × '+n;
     del.type='button';del.textContent='Quitar';del.setAttribute('aria-label','Quitar '+label(item));
     del.addEventListener('click',()=>{field.value=0;update();(list.querySelector('button')||summary).focus()});
     line.append(del);list.append(line);
   }
   link.hidden=!units||invalid;
   clear.hidden=!units&&!invalid;
   jump.textContent=units?'Ver lista ('+units+')':'Ver mi lista';
   summary.textContent=invalid?'Usa cantidades enteras de 0 a 9.999. Revisa las cantidades marcadas en el catálogo.':
     units?units+(units===1?' unidad':' unidades')+' en '+selected.length+(selected.length===1?' referencia':' referencias'):
       'Usa el signo + o escribe la cantidad junto a cada artículo.';
   link.href=base+'#lista='+selected.join(',');
 }
 for(const item of items){
   const field=qty(item);
   item.querySelector('.ti-picker').hidden=false;
   for(const b of item.querySelectorAll('[data-step]'))b.addEventListener('click',()=>{
     field.value=Math.max(0,Math.min(9999,Math.floor(field.valueAsNumber||0)+Number(b.dataset.step)));
     update();
   });
   field.addEventListener('input',update);
   field.addEventListener('change',()=>{if(field.value===''&&!field.validity.badInput){field.value=0;update()}});
 }
 summary.tabIndex=-1;
 clear.addEventListener('click',()=>{for(const el of items)qty(el).value=0;update();summary.focus()});
 input.addEventListener('input',filter);group.addEventListener('change',filter);
 catalog.hidden=cart.hidden=jump.hidden=false;
 window.addEventListener('pageshow',()=>{filter();update()});
 filter();update();
})();
