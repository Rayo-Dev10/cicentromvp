"""Contenido para búsqueda, decisión de compra y referencias a bloques públicos."""

from functools import lru_cache
from html.parser import HTMLParser
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from pathlib import Path
import re

# Cada cierre propone una decisión distinta. El texto de alcance, los requisitos y
# las preguntas del servicio siguen saliendo de portafolio.py.
DECISIONES = {
    'acpm': (
        '¿Dónde recibirás el próximo despacho?',
        'Si cambias de frente durante la semana, indica qué equipos estarán juntos el día de la visita. Para un tanque, incluye el volumen que esperas recibir en ese punto.',
        'Cotizar ACPM'),
    'solar': (
        '¿Qué sede evaluar primero?',
        'Empieza por la sede donde coinciden el consumo y las horas de sol. Cuéntanos si trabaja también los fines de semana para revisar cuánto cambia la demanda entre turnos.',
        'Consultar proyecto solar'),
    'respaldo': (
        '¿Es una prueba o una parada de planta?',
        'Indica qué procesos deben seguir activos, por cuánto tiempo y qué equipo tienes instalado. Si buscas reponer combustible, identifica también el tanque que lo recibirá.',
        'Consultar respaldo'),
    'almacenamiento': (
        '¿Instalar o ampliar un tanque?',
        'Si la operación creció, compara cuánto recibes por despacho con la capacidad disponible. Indica si necesitas un nuevo punto de suministro o una adecuación del actual.',
        'Cotizar almacenamiento'),
    'mantenimiento': (
        '¿Cuánto puede parar el equipo?',
        'Cuéntanos qué activo requiere atención, cómo afecta la producción y cuándo estaría disponible para una visita. Si hay varios equipos, indica cuál debe volver a operar primero.',
        'Consultar mantenimiento'),
    'microfiltracion': (
        '¿Qué cambió en el combustible?',
        'Describe lo observado, en qué tanque ocurrió y qué volumen contiene. Si tienes una medición previa, menciónala para acordar cómo comparar el resultado de la intervención.',
        'Consultar microfiltración'),
    'lubricantes': (
        '¿Qué referencia necesita el taller?',
        'Identifica el equipo y el componente que vas a atender. Si compras para varios talleres, indica las cantidades por referencia y por sede para comparar las presentaciones.',
        'Cotizar lubricantes'),
    'urea': (
        '¿Cuánta urea recibe cada patio?',
        'Indica la especificación que pide el fabricante, el consumo aproximado de cada patio y la presentación que puedes recibir. Así podemos revisar cantidades por destino.',
        'Cotizar urea automotriz'),
    'suministros': (
        '¿Qué insumo condiciona la fecha de entrega?',
        'Distingue las referencias que necesita cada sede para seguir operando de las que pueden llegar después. Incluye unidades y cantidades para revisar las opciones de despacho.',
        'Cotizar suministros'),
    'calidad': (
        '¿Qué soporte necesitas al recibir?',
        'Indica qué control exige tu proceso de compra y qué documento espera recibir tu equipo. Aclara si debes relacionar el resultado con un tanque, un despacho o una remisión.',
        'Consultar controles'),
    'formacion': (
        '¿Qué deberá saber hacer el equipo?',
        'Describe la tarea que quieres que el personal pueda realizar al terminar. Indica cuántas personas la ejecutan por turno y cómo comprobarás lo aprendido.',
        'Consultar capacitación'),
}

# Frases editoriales breves. Los títulos de sección, los enlaces y la ficha
# conservan sus nombres cortos. Ningún título anuncia una cobertura garantizada.
TITULOS = {
    1: 'ACPM, energía solar y servicios industriales en Colombia',
    2: 'Combustibles y servicios industriales para empresas',
    3: 'ACPM a boca de máquina para obras y maquinaria',
    4: 'Entrega de ACPM a granel en tanque para empresas',
    5: 'Soluciones de energía y suministro por sector',
    8: 'Entrega de combustible y control por remisión',
    12: 'C.I. Centro Combustibles en Manizales, Caldas',
    13: 'Consultar cobertura de ACPM por municipio',
    14: 'Solicitar cotización de productos y servicios',
    15: 'Atención al cliente y canales de contacto',
    16: 'Ficha de proveedor para compras empresariales',
    20: 'Cómo solicitar ACPM para una obra',
    21: 'Instalaciones de combustible y mantenimiento',
    22: 'Respaldo eléctrico y combustible para generadores',
    23: 'Experiencias de suministro y compra industrial',
    24: 'Guías para comparar ofertas y recibir combustible',
    25: 'Cómo conciliar entregas de ACPM y remisiones',
    26: 'Calidad y medición al recibir combustible',
    34: 'Suministro de ACPM a maquinaria y tanques',
    35: 'Tanques y almacenamiento de combustible industrial',
    36: 'Mantenimiento industrial preventivo y correctivo',
    37: 'Paneles solares para empresas y plantas industriales',
    38: 'Suministros industriales para estaciones de servicio',
    39: 'Capacitación de equipos para empresas',
    40: 'Control de calidad en entregas de combustible',
    41: 'Lubricantes para maquinaria y flotas',
    42: 'Urea automotriz para flotas y maquinaria',
    43: 'Microfiltración de combustible en tanques',
}

# Las redes deben conocer las medidas de la fotografía real. Las hojas de
# estilo siguen definiendo el recorte que usa el navegador en cada pantalla.
@lru_cache(maxsize=None)
def dimensiones_webp(path: Path):
    with path.open('rb') as image:
        data = image.read(30)
    def le(start, length):
        return int.from_bytes(data[start:start + length], 'little')
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        if data[12:16] == b'VP8X':
            return le(24, 3) + 1, le(27, 3) + 1
        if data[12:16] == b'VP8L' and data[20] == 47:
            return (le(21, 2) & 16383) + 1, ((le(21, 4) >> 14) & 16383) + 1
        if data[12:16] == b'VP8 ' and data[23:26] == b'\x9d\x01\x2a':
            return le(26, 2) & 16383, le(28, 2) & 16383
    raise ValueError('Imagen WebP no reconocida en '+str(path))


def zonas_publicas(body, servicios):
    """Marcas estáticas por página. Solo etiquetas del generador, antes del CMS.

    No se lee texto de clientes, parámetros de consulta ni datos de formularios.
    Las rutas con formularios, autenticación y documentos legales se excluyen en
    el llamador. Este marcado no instala cookies, no ejecuta JS ni envía datos.
    """
    counts = {}
    def mark(match):
        tag, attrs = match.groups()
        attr = dict(re.findall(r' ([a-z-]+)="([^"]*)"', attrs))
        classes = attr.get('class', '').split()
        dest = attr.get('href', '').split('?')[0]
        service = servicios.get(attr.get('data-service'))
        ident = attr.get('id', '')
        if 'data-track' in attr:
            return match.group()
        if tag == 'header' and 'bar' in classes:
            name = 'cabecera'
        elif tag == 'footer':
            name = 'pie'
        elif tag == 'button' and ident == 'burger':
            name = 'menu'
        elif tag == 'a' and 'navbtn' in classes:
            name = 'cotizar-menu'
        elif tag == 'a' and 'si-item' in classes:
            name = 'sector-' + dest.rstrip('/').split('/')[-1]
        elif tag == 'a' and 'btn' in classes and dest == '/cotizar/':
            name = 'cotizar'
        elif tag == 'a' and dest == '/compras/ficha-de-proveedor/' and 'line' in classes:
            name = 'ficha'
        elif service and tag in ('article', 'details', 'section'):
            name = 'servicio-' + service
        elif tag == 'section':
            key = next((c for c in classes if c not in ('wrap', 'band', 'duo', 'top')), 'bloque')
            name = 's-' + (ident or key)
        else:
            return match.group()
        counts[name] = counts.get(name, 0) + 1
        if counts[name] > 1:
            name += '-' + str(counts[name])
        if not re.fullmatch(r'[a-z][a-z0-9-]{0,47}', name):
            raise ValueError('Zona pública inválida: ' + name)
        return f'<{tag}{attrs} data-track="{name}">'
    return re.sub(r'<(section|article|details|header|footer|button|a)\b([^>]*)>', mark, body)


def robots_publico(origin):
    # El archivo anuncia el mapa canónico. Las páginas con noindex deben poder
    # leerse para que los motores conozcan esa directiva. No es control de acceso.
    return ('User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /api/\n'
            'Disallow: /cron/\nDisallow: /pqr/enviar.php\n\n'
            f'Sitemap: {origin}/sitemap.xml\n')


class ImagenesPublicas(HTMLParser):
    """Inventario de fotos en el cuerpo y condiciones para mostrarlas en el CMS.

    Recibe el cuerpo antes de transformar rutas o incorporar navegación o pie.
    Si se desactiva una tarjeta, la foto no se anuncia a través de otra página.
    """
    VACIOS = set('area base br col embed hr img input link meta param source track wbr'.split())

    def __init__(self, body):
        super().__init__()
        self.images = []
        self.context = []
        self.feed(body)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'img':
            src = attrs.get('src', '')
            if not re.fullmatch(r'/assets/[A-Za-z0-9_-]+\.webp', src):
                return
            if src.startswith(('/assets/marca', '/assets/familia-')):
                return
            if not attrs.get('alt') and src != '/assets/portada.webp':
                return
            pages = sorted({route for _,route,_ in self.context if route})
            modules = sorted({module for _,_,module in self.context if module})
            image = {'src':src}
            if pages:
                image['pages'] = pages
            if modules:
                image['modules'] = modules
            if image not in self.images:
                self.images.append(image)
        if tag not in self.VACIOS:
            route = attrs.get('data-service', '')
            if tag == 'a' and attrs.get('href','').startswith('/'):
                route = urlsplit(attrs['href']).path
            self.context.append((tag, route, attrs.get('data-module', '')))

    def handle_endtag(self, tag):
        if tag not in self.VACIOS:
            previous = self.context.pop()[0]
            if previous != tag:
                raise ValueError(f'Cierre inesperado de {tag} tras {previous}')


def mapa_publico(origin, pages):
    root = ET.Element('urlset', {'xmlns':'http://www.sitemaps.org/schemas/sitemap/0.9',
                                'xmlns:image':'http://www.google.com/schemas/sitemap-image/1.1'})
    for route, meta in sorted(pages.items()):
        if not meta['indexable']:
            continue
        entry = ET.SubElement(root, 'url')
        ET.SubElement(entry, 'loc').text = origin + route
        for path in dict.fromkeys(img['src'] for img in meta['images']):
            ET.SubElement(ET.SubElement(entry, 'image:image'), 'image:loc').text = origin + path
    ET.indent(root)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)
