(() => {
  'use strict';
  const filters = document.querySelector('#pu-filters');
  if (!filters) return;

  const fields = filters.elements;
  const validate = () => {
    const reversed = fields.desde.value && fields.hasta.value && fields.desde.value > fields.hasta.value;
    fields.hasta.setCustomValidity(reversed ? 'Elige una fecha igual o posterior al inicio del periodo.' : '');
  };
  filters.addEventListener('input', validate);
  fields.proyecto.addEventListener('change', () => {
    // El nuevo proyecto puede no contar con los mismos equipos, frentes o remisiones.
    if (fields.frente) fields.frente.value = '';
    fields.destino.value = '';
    filters.querySelectorAll('input[type="hidden"], .pu-chip').forEach(node => node.remove());
  });

  const dialog = document.getElementById('pu-dialog');
  if (!dialog || !dialog.showModal) return;
  const content = document.getElementById('pu-content');
  document.querySelectorAll('.pu-details summary').forEach(summary => {
    summary.setAttribute('aria-haspopup', 'dialog');
    summary.addEventListener('click', event => {
      event.preventDefault();
      content.replaceChildren(summary.nextElementSibling.cloneNode(true));
      dialog.showModal();
    });
  });
  dialog.addEventListener('close', () => content.replaceChildren());
  document.getElementById('pu-print').addEventListener('click', () => window.print());
})();
