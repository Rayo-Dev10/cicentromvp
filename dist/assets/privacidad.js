/* La preferencia es local. Restablecerla no concede permisos de medición detallada. */
(() => {
  'use strict';
  const optOut = document.getElementById('ci-rechazar');
  const reset = document.getElementById('ci-restablecer');
  const status = document.getElementById('ci-eleccion');
  if (!optOut || !reset || !status) return;
  const key = 'ci-medicion';
  const day = () => Math.floor(Date.now() / 86400000);
  const render = () => {
    try {
      const saved = JSON.parse(localStorage.getItem(key));
      const off = saved?.eleccion === 'no' && saved.hasta > day();
      optOut.hidden = !!off;
      reset.hidden = !off;
      if (off) status.textContent = 'Medición rechazada en este navegador. La preferencia se conserva hasta 180 días.';
    } catch { optOut.hidden = false; }
  };
  const fail = () => {status.textContent = 'Este navegador no pudo guardar la preferencia. Puedes activar la señal de privacidad global GPC.';};
  optOut.addEventListener('click', () => {
    try {
      localStorage.setItem(key, JSON.stringify({aviso:'1',hasta:day()+180,eleccion:'no'}));
      render();
      reset.focus();
    } catch {fail();}
  });
  reset.addEventListener('click', () => {
    try {
      localStorage.removeItem(key);
      status.textContent = 'Preferencias restablecidas. La medición detallada requiere aceptación.';
      render();
      optOut.focus();
    } catch {fail();}
  });
  render();
})();
