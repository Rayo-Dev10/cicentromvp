"""El mismo ejercicio pedagógico en las etapas de entrega y la guía impresa.
Solo datos ficticios. No depende del portal privado ni emite soportes."""
from decimal import Decimal

EJEMPLO = (
    ('EX-04','T-101','08:15',Decimal('90.00')),
    ('EX-12','T-102','09:05',Decimal('145.00')),
)


def gal(valor):
    return f'{valor:.2f}'.replace('.',',')


def ejemplo_entrega(tipo):
    equipo,folio,hora,cantidad=EJEMPLO[0]
    if tipo=='medicion':
        contenido=f'''<div class="eg-meter">
          <div class="eg-head"><b>ACPM</b><span>Equipo {equipo}</span></div>
          <div class="eg-display"><small>Volumen entregado</small>
            <strong>{gal(cantidad)} <span>gal</span></strong></div>
          <div class="eg-tail"><b>Fin del despacho</b><span>{hora}</span></div></div>'''
        etiqueta='Ejemplo de medición'
    elif tipo=='tirilla':
        contenido=f'''<div class="eg-slip">
          <div class="eg-head"><b>Tirilla</b><span>{folio}</span></div>
          <dl><div><dt>Equipo</dt><dd>{equipo}</dd></div>
          <div><dt>Fecha</dt><dd>03/06/2026</dd></div>
          <div><dt>Hora</dt><dd>{hora}</dd></div>
          <div><dt>Producto</dt><dd>ACPM</dd></div></dl>
          <div class="eg-tail"><b>Entrega</b><strong>{gal(cantidad)} gal</strong></div></div>'''
        etiqueta='Ejemplo de una tirilla'
    elif tipo=='remision':
        rows=''.join(f'<tr><th scope="row">{eq}</th><td>{ticket}</td><td>{gal(qty)}</td></tr>' for eq,ticket,_,qty in EJEMPLO)
        total=gal(sum(qty for *_,qty in EJEMPLO))
        contenido=f'''<div class="eg-doc">
          <div class="eg-head"><b>Remisión</b><span>R-40</span></div>
          <table aria-label="Entregas de ACPM del 3 de junio de 2026">
          <thead><tr><th scope="col">Equipo</th><th scope="col">Tirilla</th><th scope="col">Galones</th></tr></thead>
          <tbody>{rows}</tbody>
          <tfoot><tr><th scope="row" colspan="2">Total de ACPM</th><td>{total}</td></tr></tfoot></table></div>'''
        etiqueta='Ejemplo de remisión agrupada'
    else:
        raise ValueError('Etapa desconocida')
    return f'<figure class="eg-view eg-{tipo}"><figcaption>{etiqueta}</figcaption>{contenido}</figure>'
