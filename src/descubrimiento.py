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
    1: 'Proveedor de ACPM y energía solar en Colombia',
    2: 'Combustibles y servicios para la industria',
    3: 'ACPM a boca de máquina para obras y minería',
    4: 'Entrega de ACPM a granel para tanques',
    5: 'Combustibles y energía por sector industrial',
    6: 'ACPM y mantenimiento para maquinaria minera',
    7: 'Suministro de ACPM para obras viales',
    8: 'Cómo verificar una entrega de ACPM en obra',
    12: 'C.I. Centro Combustibles en Manizales, Caldas',
    13: 'Cobertura de entregas de ACPM por municipio',
    14: 'Cotizar ACPM, energía y servicios industriales',
    15: 'Atención al cliente, PQRS y contactos por área',
    16: 'Ficha de proveedor para compras empresariales',
    17: 'Energía solar y mantenimiento para industrias',
    20: 'Cómo cotizar ACPM para una obra',
    21: 'Instalación y mantenimiento de tanques',
    22: 'Respaldo eléctrico y ACPM para generadores',
    23: 'Experiencias de suministro y compra industrial',
    24: 'Guías de compra y recepción de combustible',
    25: 'Cómo conciliar entregas de ACPM y remisiones',
    26: 'Medición y calidad del combustible en obra',
    27: 'ACPM y suministros para obras civiles',
    28: 'ACPM y energía solar para el sector agrícola',
    29: 'Energía solar y respaldo para granjas avícolas',
    30: 'ACPM, urea y lubricantes para flotas',
    31: 'Reservas de ACPM para plantas eléctricas',
    32: 'Respaldo eléctrico para telecomunicaciones',
    33: 'Energía solar y respaldo para comercios',
    34: 'Suministro de ACPM a maquinaria y tanques',
    35: 'Tanques de almacenamiento de combustible',
    36: 'Mantenimiento industrial preventivo y correctivo',
    37: 'Paneles solares para empresas',
    38: 'Suministros para estaciones de servicio',
    39: 'Capacitación en recepción de combustible',
    40: 'Control de calidad en entregas de combustible',
    41: 'Lubricantes para maquinaria y flotas',
    42: 'Urea automotriz para flotas y maquinaria',
    43: 'Microfiltración de combustible en tanques',
}

# Las fichas de servicio conservan su descripción en PORTAFOLIO.
DESCRIPCIONES = {
    1: 'Cotiza diésel (ACPM) a boca de máquina o a tanque, paneles solares y servicios industriales para tu empresa. Consulta la cobertura de tu proyecto.',
    2: 'Compara opciones de abastecimiento, almacenamiento, mantenimiento y energía solar. Elige los servicios que necesitas y solicita una propuesta conjunta.',
    3: 'Programa el suministro de diésel en el frente de trabajo. Identifica cada máquina por su placa o código y verifica la hora y los galones recibidos.',
    4: 'Solicita una entrega de diésel a granel para tu obra o planta. Indica la capacidad disponible, los galones por despacho y el acceso al tanque.',
    5: 'Encuentra opciones de combustible y energía según tu operación. Revisa las condiciones de acceso y los datos que necesitas para cotizar por sector.',
    6: 'Cotiza ACPM para maquinaria minera por frente y turno. Distingue los equipos de cada contratista y consulta lubricantes y mantenimiento durante las paradas.',
    7: 'Consulta entregas de ACPM para pavimentadoras y compactadores. Identifica el tramo, los accesos y los horarios de cada frente a medida que avanza la vía.',
    8: 'Sigue el recorrido del ACPM hasta la máquina y revisa el comprobante. Un ejemplo muestra cómo conciliar dos entregas agrupadas en una remisión.',
    13: 'Consulta si podemos entregar ACPM en el municipio de tu proyecto. Describe la ruta de acceso, la frecuencia y el punto donde recibirás el combustible.',
    17: 'Evalúa paneles solares según el consumo diurno de tu planta. Consulta mantenimiento de equipos, revisión de tanques y microfiltración durante las paradas.',
    20: 'Prepara una solicitud de ACPM para construcción. Separa el consumo mensual de los galones por despacho e indica el punto de entrega y quién recibirá.',
    24: 'Prepara una cotización por línea de servicio, compara propuestas de proveedores y revisa las remisiones de combustible antes de conciliar entregas.',
    25: 'Aprende a comparar los galones de cada tirilla con el total de la remisión. Revisa un ejemplo y evita contabilizar dos veces la misma entrega de ACPM.',
    26: 'Distingue la medición de galones de la revisión de calidad del combustible. Consulta qué comprobar al recibir ACPM y cómo informar una diferencia.',
    27: 'Organiza el suministro de combustible por etapa de construcción. Cotiza ACPM para excavadoras, insumos de obra y capacitación para las cuadrillas.',
    28: 'Estima el ACPM y los lubricantes que necesita tu maquinaria durante la cosecha. Consulta paneles solares según los horarios de riego y acopio de tu finca.',
    29: 'Identifica los equipos que deben seguir activos en cada galpón. Consulta energía solar, respaldo eléctrico y mantenimiento para tu granja avícola.',
    30: 'Compara el abastecimiento de ACPM por vehículo con la entrega al tanque del patio. Cotiza urea automotriz y lubricantes por referencia para tu taller.',
    31: 'Planea la reposición de ACPM según la autonomía de tus generadores. Consulta opciones de almacenamiento y microfiltración del combustible en reserva.',
    32: 'Prioriza las estaciones de telecomunicaciones por autonomía y acceso. Consulta reposición de ACPM y revisión de combustible en sitios remotos.',
    33: 'Evalúa paneles solares por local y define qué equipos requieren respaldo eléctrico. Coordina las visitas de mantenimiento con el horario de cada sede.',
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


# Fechas de las últimas ediciones verificadas del contenido principal, por ID
# estable. Al publicar código con cambios editoriales, actualizar SOLO sus IDs.
# Nunca usar la fecha de compilación ni la de consulta. El CMS suma posteriormente
# sus publicaciones en vivo. Las rutas nuevas sin fecha no se datan por defecto.
EDICIONES = {
    n:fecha for fecha, ids in [
        ('2027-01-01T11:51:07-05:00', (13,15)),                    # 3bffb38
        ('2027-01-01T14:13:01-05:00', (10,12,16)),                 # 39a1029
        ('2027-01-01T15:08:21-05:00', (18,)),                     # e796bef
        ('2027-01-01T16:57:25-05:00', (3,20,34,37,40,41)),         # fed8c40
        ('2027-01-01T17:33:01-05:00',                              # d74c4ba
         (1,2,4,5,6,7,8,17,19,21,22,23,24,25,26,27,28,29,30,31,32,33,35,36,38,39,42,43,44)),
        ('2027-01-01T23:05:00-05:00', (14,15,18,29)),                                     # Canales de cotización
    ] for n in ids
}


def mapa_publico(origin, pages):
    root = ET.Element('urlset', {'xmlns':'http://www.sitemaps.org/schemas/sitemap/0.9',
                                'xmlns:image':'http://www.google.com/schemas/sitemap-image/1.1'})
    for route, meta in sorted(pages.items()):
        if not meta['indexable']:
            continue
        entry = ET.SubElement(root, 'url')
        ET.SubElement(entry, 'loc').text = origin + route
        if meta.get('lastmod'):
            ET.SubElement(entry, 'lastmod').text = meta['lastmod']
        for path in dict.fromkeys(img['src'] for img in meta['images']):
            ET.SubElement(ET.SubElement(entry, 'image:image'), 'image:loc').text = origin + path
    ET.indent(root)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)
