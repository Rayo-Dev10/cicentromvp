"""Catálogo de solicitudes. Las referencias y el costo los confirma Comercial."""
from html import escape

# Claves permanentes de grupo y artículo, sin relación con códigos de inventario.
FAMILIAS={'filtros':'Filtración','conexion':'Conexión','despacho':'Despacho'}
ARTICULOS=(
 ('filtro','filtros','Filtro de combustible','Indica el equipo, su modelo y la referencia impresa en el filtro.'),
 ('elemento','filtros','Elemento filtrante','Para el repuesto de una carcasa, anota sus medidas y la referencia del fabricante.'),
 ('acople','conexion','Acople rápido','Confirma diámetro, tipo de conexión y producto que va a circular.'),
 ('adaptador','conexion','Adaptador de rosca','Relaciona el tipo y la medida de la rosca de cada extremo.'),
 ('sello','conexion','Empaque de conexión','Describe el diámetro, el material requerido y el fluido de uso.'),
 ('manguera','despacho','Manguera de despacho','Indica la longitud por manguera, el diámetro y las conexiones de sus extremos.'),
 ('pistola','despacho','Pistola de suministro','Anota el combustible, el tipo de cierre y el caudal requerido.'),
 ('medidor','despacho','Medidor de caudal','Indica producto, rango de caudal, unidad de lectura y diámetro de la línea.'),
)
def tienda(photo,link,kicker):
    if len(set(x[0] for x in ARTICULOS))!=len(ARTICULOS): raise ValueError('Artículo repetido')
    rows=''
    for key,group,title,desc in ARTICULOS:
        rows+=f'''<article class="ti-item" data-item="{key}" data-group="{group}">
          <div><span>{FAMILIAS[group]}</span><h3>{escape(title)}</h3><p>{escape(desc)}</p></div>
          <div class="ti-picker" hidden><button type="button" data-step="-1" aria-label="Restar una unidad de {title}">−</button>
            <input type="number" inputmode="numeric" min="0" max="9999" step="1" value="0" autocomplete="off" aria-label="Cantidad de {title}">
            <button type="button" data-step="1" aria-label="Añadir una unidad de {title}">+</button></div></article>'''
    options=''.join(f'<option value="{k}">{v}</option>' for k,v in FAMILIAS.items())
    return f'''<section class="wrap ti-shop">
     <div class="ti-cover"><div>{kicker("Tienda de suministros")}<h1>Insumos para tu operación</h1>
       <p>Elige los artículos y las cantidades para solicitar una cotización. Comercial confirma la referencia, la disponibilidad y el precio antes de cualquier compra.</p></div>
       {photo('linea-suministros','Insumos para mantenimiento',early=True)}</div>
     <div class="ti-layout"><div><div class="ti-heading"><h2>Catálogo</h2><a hidden class="ti-jump" href="#lista-tienda">Ver mi lista</a></div>
       <div class="ti-search" hidden><label>Buscar un artículo<input type="search" maxlength="80" placeholder="Ej. acople"></label>
       <label>Familia<select><option value="">Todas</option>{options}</select></label></div>
       <div role="status" class="ti-message"></div>
       <div class="ti-stock">{rows}</div>
       <p class="ti-other">¿Buscas otra referencia? {link(14,'Envíanos tu listado','line','?linea=suministros')}</p></div>
       <aside id="lista-tienda" hidden><h2>Tu lista</h2><p class="ti-total" role="status"></p>
       <ul></ul>
       <a class="btn ti-request" href="/cotizar/?linea=suministros" hidden>Continuar a cotización</a>
       <button type="button" class="ti-clear line" hidden>Vaciar lista</button>
       <p>En el formulario podrás añadir medidas y referencias. La lista es una solicitud de precio. No se realiza ningún cobro.</p></aside>
     </div></section>'''
