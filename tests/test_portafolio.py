"""Recorridos de Compras en compilaciones temporales, sin navegador ni servicios externos.

Ejecutar con python -B tests/test_portafolio.py -v.
"""
from functools import lru_cache
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.guias_areas import GUIAS
from src.portafolio import PORTAFOLIO
from src.proveedor import LINEAS

ORIGIN = 'https://portafolio.invalid'
SHEET = '/compras/ficha-de-proveedor/'
EXPECTED = {
    'acpm', 'almacenamiento', 'mantenimiento', 'respaldo', 'solar', 'urea',
    'lubricantes', 'microfiltracion', 'suministros', 'calidad', 'formacion',
}


class Document(HTMLParser):
    """Árbol consultable con la biblioteca estándar. Ignora el formato y las clases CSS."""
    void = set('area base br col embed hr img input link meta param source track wbr'.split())

    def __init__(self, path):
        super().__init__()
        self.tree = ET.TreeBuilder()
        self.feed(path.read_text(encoding='utf-8'))
        self.close()
        self.root = self.tree.close()
        self.main = self.root.find('.//main')

    def handle_starttag(self, tag, attrs):
        self.tree.start(tag, {key: value or '' for key, value in attrs})
        if tag in self.void:
            self.tree.end(tag)

    def handle_endtag(self, tag):
        if tag not in self.void:
            self.tree.end(tag)

    def handle_data(self, data):
        self.tree.data(data)

    def meta(self, name):
        return next(node.get('content') for node in self.root.iter('meta')
                    if name in (node.get('name'), node.get('property')))

    def graph(self):
        data = self.root.find('.//script[@type="application/ld+json"]')
        return {item['@type']: item for item in json.loads(data.text)['@graph']}


def visible(node):
    return ' '.join(' '.join(node.itertext()).split())


def links(node):
    return {a.get('href') for a in node.iter('a')}


def build(folder, *flags):
    subprocess.run([sys.executable, '-B', str(ROOT/'build.py'), '--out', str(folder), *flags],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


class Portfolio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)/'web'
        build(cls.folder, '--live', '--host', ORIGIN)
        cls.catalog = json.loads((cls.folder/'catalog.json').read_text(encoding='utf-8'))
        cls.guide = cls.page('/guias/').main
        cls.sheet = cls.page(SHEET).main
        cls.routes = {item.get('id').removeprefix('guia-'): item.get('data-service')
                      for item in cls.guide.iterfind('.//*[@id][@data-service]')
                      if item.get('id').startswith('guia-')}
        cls.addClassCleanup(cls.page.cache_clear)

    @classmethod
    @lru_cache(maxsize=None)
    def page(cls, path):
        return Document(cls.folder/path.strip('/')/'index.html')

    def block(self, main, identifier):
        matches = main.findall(f'.//*[@id="{identifier}"]')
        self.assertEqual(len(matches), 1, identifier)
        return matches[0]

    def test_home_family_covers(self):
        columns = self.page('/').main.find('.//div[@class="pf-columns"]')
        families = {
            'energia': ('acpm', 'solar', 'respaldo'),
            'instalaciones': ('almacenamiento', 'mantenimiento', 'microfiltracion'),
            'productos': ('lubricantes', 'urea', 'suministros'),
            'equipo': ('calidad', 'formacion'),
        }
        self.assertEqual(len(columns), len(families))
        photos = set()
        for group, (key, slugs) in zip(columns, families.items()):
            self.assertEqual([a.get('href') for a in group.iter('a')], [self.routes[s] for s in slugs])
            self.assertEqual(len(group.findall('.//img')), 1)
            image = group.find('./h3/picture/img')
            source = group.find('./h3/picture/source')
            self.assertEqual(image.get('alt'), '')
            self.assertEqual(image.get('loading'), 'lazy')
            self.assertEqual((image.get('width'), image.get('height')), ('800', '400'))
            self.assertEqual(image.get('src'), f'/assets/familia-{key}.webp')
            self.assertEqual(source.get('srcset'), f'/assets/familia-{key}-movil.webp')
            large, small = [(self.folder/path.lstrip('/')).read_bytes()
                            for path in (image.get('src'), source.get('srcset'))]
            self.assertLess(len(small), len(large))
            for blob in (large, small):
                self.assertEqual(blob[8:12], b'WEBP')
                photos.add(sha256(blob).digest())
        self.assertEqual(len(photos), 2*len(families))
        self.assertFalse(self.page('/empresa/').main.findall('.//div[@class="pf-columns"]//img'))

    def test_public_catalog_and_cms(self):
        for source in (PORTAFOLIO, GUIAS, LINEAS, self.routes):
            self.assertEqual(set(source), EXPECTED)
        paths = set(self.routes.values())
        self.assertEqual(len(paths), 11)
        self.assertTrue(paths <= links(self.page('/').main))
        catalog = self.page('/soluciones/').main
        tiles = list(catalog.iterfind('.//*[@data-service]'))
        self.assertCountEqual([node.get('data-service') for node in tiles], paths)
        self.assertEqual(self.catalog['origin'], ORIGIN)
        images, page_ids = set(), set()
        for key, path in self.routes.items():
            with self.subTest(line=key):
                data = PORTAFOLIO[key]
                self.assertTrue(path.startswith('/soluciones/'))
                tile = next(node for node in tiles if node.get('data-service') == path)
                self.assertIn(path, links(tile))
                self.assertIn(data['nombre'], visible(tile))
                self.assertIn(data['resumen'], visible(tile))
                image = '/assets/' + data['imagen'] + '.webp'
                self.assertIn(image, {i.get('src') for i in tile.iter('img')})
                blob = (self.folder/image.lstrip('/')).read_bytes()
                self.assertTrue(blob)
                images.add(sha256(blob).digest())
                item = self.catalog['pages'][path]
                page_ids.add(item['id'])
                self.assertEqual(item['fields']['title'], data['titulo'])
                self.assertEqual(item['fields']['lead'], data['intro'])
                self.assertTrue(data['alt'].strip())
                self.assertTrue(any(i.get('src') == image and i.get('alt') == data['alt']
                                    for i in self.page(path).main.iter('img')))
        self.assertEqual(len(images), len(paths))
        self.assertEqual(len(page_ids), len(paths))

    def test_service_content_and_seo(self):
        sitemap = {node.text for node in ET.parse(self.folder/'sitemap.xml').iter()
                   if node.tag=='{http://www.sitemaps.org/schemas/sitemap/0.9}loc'}
        descriptions, questions = set(), set()
        for key, path in self.routes.items():
            with self.subTest(line=key):
                page = self.page(path)
                data = PORTAFOLIO[key]
                body = visible(page.main)
                self.assertEqual([visible(h) for h in page.main.iter('h1')], [data['titulo']])
                self.assertIn(data['intro'], body)
                for group in ('datos', 'alcance', 'faq'):
                    self.assertGreaterEqual(len(data[group]), 3)
                    for title, text in data[group]:
                        self.assertIn(title, body)
                        self.assertIn(text, body)
                url = ORIGIN + path
                self.assertIn(url, sitemap)
                self.assertEqual(page.root.find('.//link[@rel="canonical"]').get('href'), url)
                self.assertNotIn('noindex', page.meta('robots'))
                self.assertEqual(page.meta('og:url'), url)
                self.assertEqual(page.meta('og:image'), ORIGIN+'/assets/'+data['imagen']+'.webp')
                self.assertEqual(page.meta('description'), data['meta'])
                self.assertEqual(page.meta('og:description'), data['meta'])
                self.assertNotIn(data['meta'], descriptions)
                descriptions.add(data['meta'])
                graph = page.graph()
                service = graph['Service']
                self.assertEqual(service['provider']['@id'], graph['Organization']['@id'])
                self.assertEqual(service['url'], url)
                self.assertEqual(service['description'], data['meta'])
                self.assertEqual(graph['BreadcrumbList']['itemListElement'][-1]['item'], url)
                faq = graph['FAQPage']['mainEntity']
                self.assertCountEqual([(q['name'], q['acceptedAnswer']['text']) for q in faq], data['faq'])
                for query, _ in data['faq']:
                    self.assertNotIn(query, questions)
                    questions.add(query)

    def test_guides_and_purchase_links(self):
        quote = self.page('/cotizar/').main
        choices = {opt.get('value') for opt in quote.iterfind('.//select[@name="linea"]/option')}
        self.assertTrue(EXPECTED <= choices)
        for key, path in self.routes.items():
            with self.subTest(line=key):
                service = self.page(path).main
                guide = self.block(self.guide, 'guia-'+key)
                sheet = self.block(self.sheet, 'linea-'+key)
                self.assertEqual(sheet.get('data-service'), path)
                control = self.sheet.find(f'.//label[@data-service="{path}"]//input[@name="linea"]')
                self.assertEqual(control.get('value'), key)
                info = GUIAS[key]
                self.assertGreaterEqual(len(info['pasos']), 3)
                text = visible(guide)
                for field in ('titulo', 'entrada', 'ejemplo', 'pregunta'):
                    self.assertIn(info[field], text)
                for title, body in info['pasos']:
                    self.assertIn(title, text)
                    self.assertIn(body, text)
                for source in (service, guide, sheet):
                    self.assertIn('/cotizar/?linea='+key, links(source))
                for source in (service, guide):
                    self.assertIn(SHEET+'?lineas='+key, links(source))
                self.assertIn(path, links(sheet))
                self.assertIn(path, links(guide))
                self.assertIn('/guias/#guia-'+key, links(service))
                related = PORTAFOLIO[key]['relacionadas']
                self.assertGreaterEqual(len(set(related)), 2)
                self.assertNotIn(key, related)
                for other in related:
                    self.assertIn(self.routes[other], links(service))

    def test_sector_cross_links(self):
        cases = {}
        for key, route in self.routes.items():
            page = self.page(route).main
            self.assertCountEqual(PORTAFOLIO[key]['sectores'], GUIAS[key]['sectores'])
            for sector, application in GUIAS[key]['sectores'].items():
                with self.subTest(line=key, sector=sector):
                    path = '/sectores/'+sector+'/'
                    self.assertIn(path+'#aplicacion-'+key, links(page))
                    self.assertIn(application, visible(page))
                    block = self.block(self.page(path).main, 'aplicacion-'+key)
                    self.assertEqual(block.get('data-service'), route)
                    self.assertIn(route+'?sector='+sector, links(block))
                    self.assertIn(application, visible(block))
                    cases[(path, key)] = application
        self.assertEqual(len(cases), 44)
        self.assertEqual(len(set(cases.values())), len(cases))
        sector_paths = {p for p in self.catalog['pages'] if p.startswith('/sectores/') and p != '/sectores/'}
        self.assertEqual(len(sector_paths), 10)
        self.assertEqual({path for path, key in cases}, sector_paths)
        for path in sector_paths:
            found = [n.get('id').removeprefix('aplicacion-') for n in self.page(path).main.iterfind('.//*[@id]')
                     if n.get('id').startswith('aplicacion-')]
            self.assertCountEqual(found, [key for sector, key in cases if sector == path])

    def test_static_contacts_and_relative_paths(self):
        for flags in [('--base-path', '/demostracion'), ('--offline',)]:
            with self.subTest(flags=flags), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                build(folder, *flags)
                directory = Document(folder/'index.html').main.find('.//div[@class="pf-columns"]')
                for picture in directory.iter('picture'):
                    for url in (picture.find('source').get('srcset'), picture.find('img').get('src')):
                        prefix = '' if '--offline' in flags else '/demostracion/'
                        self.assertEqual(url.startswith('/'), bool(prefix), url)
                        self.assertTrue((folder/url.removeprefix(prefix)).is_file(), url)
                sheet = Document(folder/SHEET.strip('/')/'index.html').main
                guides = Document(folder/'guias/index.html').main
                for key, path in self.routes.items():
                    service = Document(folder/path.strip('/')/'index.html')
                    self.assertIn('noindex', service.meta('robots'))
                    for source in (service.main, self.block(sheet, 'linea-'+key), self.block(guides, 'guia-'+key)):
                        hrefs = links(source)
                        bodies = [parse_qs(urlsplit(link).query).get('body', [''])[0]
                                  for link in hrefs if link.startswith('mailto:lidercomercial@cicentro.com.co?')]
                        self.assertTrue(any(LINEAS[key].solicitud in body for body in bodies), key)
                        for url in (urlsplit(link) for link in hrefs):
                            if url.scheme or not url.path:
                                continue
                            if '--offline' in flags:
                                self.assertFalse(url.path.startswith('/'), url.path)
                            else:
                                self.assertTrue(url.path.startswith('/demostracion/'), url.path)


if __name__ == '__main__':
    unittest.main()
