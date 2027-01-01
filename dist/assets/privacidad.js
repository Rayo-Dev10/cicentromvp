/* Retirar el permiso desde Privacidad no requiere cargar el módulo de medición. */
(() => {
  'use strict';
  const button = document.getElementById('ci-rechazar');
  const status = document.getElementById('ci-eleccion');
  if (!button || !status) return;
  const key = 'ci-medicion';
  button.hidden = false;
  button.addEventListener('click', () => {
    try {
      const hasta = Math.floor(Date.now() / 86400000) + 180;
      localStorage.setItem(key, JSON.stringify({aviso: '1', hasta, eleccion: 'no'}));
      status.textContent = 'Medición rechazada en este navegador. Puedes cambiarla en las páginas que ofrezcan la opción.';
    } catch {
      status.textContent = 'El navegador no permitió guardar la elección. Cierra las demás pestañas del sitio y borra sus datos en la configuración del navegador.';
    }
  });
})();
