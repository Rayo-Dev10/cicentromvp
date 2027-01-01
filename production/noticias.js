(() => {
  'use strict';
  const city=document.getElementById('n-city'), fuel=document.getElementById('n-fuel');
  const gal=document.getElementById('n-gal'), total=document.getElementById('n-cost');
  if(!city || !fuel || !gal || !total) return;
  const pesos=new Intl.NumberFormat('es-CO',{maximumFractionDigits:0});
  const money=n => '$'+pesos.format(n);
  function update(){
    const [a,b]=JSON.parse(city.value)[fuel.selectedIndex];
    if(!gal.validity.valid || !Number.isFinite(gal.valueAsNumber)){
      total.textContent='Escriba entre 0 y 100.000.000 de galones, con máximo dos decimales.';
      return;
    }
    const delta=Math.round(gal.valueAsNumber*(b-a));
    const amount=document.createElement('strong');
    amount.textContent=money(Math.abs(delta))+(delta<0?' menos':delta>0?' más':' de diferencia')+' al mes';
    total.replaceChildren(amount,document.createTextNode('Diciembre de 2026 · '+money(a)+' / gal. Enero de 2027 · '+money(b)+' / gal.'));
  }
  for(const el of [city,fuel,gal]) el.addEventListener('input',update);
  city.closest('.n-fields').hidden=false;
  update();
})();
