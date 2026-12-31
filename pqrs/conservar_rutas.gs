// Ejecutar en la versión anterior únicamente con los destinos vigentes ya revisados.
// Ejecutar otra vez conserva los valores guardados por el administrador.
function CONSERVAR_RUTAS_VIGENTES(){
  const usuario=Session.getActiveUser().getEmail().toLowerCase();
  if(usuario!==CONFIG.cuenta || Session.getEffectiveUser().getEmail().toLowerCase()!==usuario)throw Error('Cuenta no autorizada.');
  const p=PropertiesService.getScriptProperties();
  if(p.getProperty('areasActivas')!=='si')return;
  const rutas={};
  for(const [area,lista] of Object.entries(CONFIG.areas)){
    if(area==='Comercial'||p.getProperty('ruta.'+area)!==null)continue;
    const correos=lista.join(',').toLowerCase().split(',').map(x=>x.trim()).filter(Boolean);
    if(correos.some(x=>!/^[^@\s,]+@[^@\s,]+\.[^@\s,]+$/.test(x)))throw Error('Revise el área '+area);
    if(correos.length)rutas['ruta.'+area]=[...new Set(correos)].join(',');
  }
  if(Object.keys(rutas).length)p.setProperties(rutas,false);
  console.log('Áreas conservadas: '+Object.keys(rutas).length);
}
