"""Regresión de recorridos y metadatos, con páginas efímeras y sin llamadas de red.

python -B tests/test_descubrimiento.py -v
La prueba del editor requiere PHP CLI con DOM. El resto usa la biblioteca estándar.
"""
from pathlib import Path
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_portafolio import build, Document, ORIGIN, ROOT, visible
from src.descubrimiento import DECISIONES, dimensiones_webp


class Descubrimiento(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.web = Path(temp.name) / 'web'
        build(cls.web, '--live', '--host', ORIGIN)
        cls.catalog = json.loads((cls.web / 'catalog.json').read_text())
        cls.docs = {path: Document(cls.web / path.strip('/') / 'index.html')
                    for path in cls.catalog['pages']}

    def test_publicacion_canonica(self):
        urls = {x.text for x in ET.parse(self.web / 'sitemap.xml').iter() if x.tag=='{http://www.sitemaps.org/schemas/sitemap/0.9}loc'}
        self.assertEqual(urls, {ORIGIN+p for p in self.docs if p != '/pulso/'})
        self.assertNotIn(ORIGIN+'/noticias/', urls)
        titles = set()
        for path, doc in self.docs.items():
            with self.subTest(path=path):
                title = doc.root.find('.//title').text
                self.assertNotIn(title, titles)
                titles.add(title)
                self.assertEqual(doc.meta('description'), self.catalog['pages'][path]['description'])
                for prefix in ('og:', 'twitter:'):
                    self.assertEqual(title, doc.meta(prefix+'title'))
                    self.assertEqual(doc.meta('description'), doc.meta(prefix+'description'))
                self.assertEqual(doc.meta('og:url'), ORIGIN+path)
                self.assertEqual(doc.meta('og:url'), doc.root.find('.//link[@rel="canonical"]').get('href'))
                if path == '/pulso/':
                    self.assertIn('noindex', doc.meta('robots'))
                else:
                    self.assertIn('max-image-preview:large', doc.meta('robots'))

    def test_robots_y_mapa_con_imagenes(self):
        robots = (self.web / 'robots.txt').read_text().splitlines()
        self.assertIn('Allow: /', robots)
        self.assertNotIn('Disallow: /', robots)
        self.assertIn('Disallow: /admin', robots)
        self.assertIn('Sitemap: '+ORIGIN+'/sitemap.xml', robots)
        ns = {'s':'http://www.sitemaps.org/schemas/sitemap/0.9',
              'i':'http://www.google.com/schemas/sitemap-image/1.1'}
        xml = ET.parse(self.web / 'sitemap.xml')
        for entry in xml.findall('s:url', ns):
            route=urlsplit(entry.findtext('s:loc', namespaces=ns)).path
            date=entry.findtext('s:lastmod', namespaces=ns)
            self.assertRegex(date or '', r'^\d{4}-\d{2}-\d{2}(T.*)?$')
            self.assertEqual(date,self.catalog['pages'][route]['lastmod'])
        page_urls = []
        for node in xml.findall('s:url', ns):
            canonical = node.findtext('s:loc', namespaces=ns)
            page_urls.append(canonical)
            path = urlsplit(canonical).path
            images = [loc.text for loc in node.findall('i:image/i:loc', ns)]
            self.assertEqual(len(set(images)), len(images))
            self.assertLessEqual(len(images), 1000)
            public = {ORIGIN+img.get('src') for img in self.docs[path].main.iter('img')}
            self.assertTrue(set(images) <= public)
            if self.catalog['pages'][path].get('service'):
                self.assertIn(self.docs[path].meta('og:image'), images)
            for image in images:
                self.assertTrue((self.web/urlsplit(image).path.lstrip('/')).is_file())
                self.assertNotIn('/marca', image)
        self.assertEqual(page_urls, sorted(set(page_urls)))
        self.assertTrue(all('?' not in url and '#' not in url for url in page_urls))

    @unittest.skipUnless(shutil.which('php'), 'Requiere PHP')
    def test_mapa_publicado_y_marcas_de_tiempo(self):
        code = r"""
        require 'production/cms.php';
        $catalog=json_decode(file_get_contents($argv[1].'/catalog.json'),true,32,JSON_THROW_ON_ERROR);
        $s=['modules'=>array_fill_keys(array_keys($catalog['modules']),true),'pages'=>[]];
        foreach ($catalog['pages'] as $p=>$item) $s['pages'][$p]=['on'=>true];
        $s['pages']['/soluciones/paneles-solares/']['on']=false;
        $s['modules']['sectores']=false;
        $origin=$catalog['origin'];
        $xml=[];
        foreach ($catalog['pages'] as $route=>$meta) {
            if (!cms_indexable($route,$catalog,$s)) continue;
            $xml[$route]=cms_sitemap_entry($origin.$route,cms_sitemap_images($meta,$catalog,$s));
        }
        $images=[$origin.'/a.webp?a=1&b=2',$origin.'/a.webp?a=1&b=2','https://otro.invalid/p.webp',''];
        echo json_encode([$xml, cms_sitemap_entry($origin.'/n/', $images,'2026-02-30'),
                                 cms_sitemap_entry($origin.'/n/', [],'2026-12-31T16:35:20-05:00')]);
        """
        entries, invalid, valid = json.loads(subprocess.check_output(
            ['php','-r',code,str(self.web)],cwd=ROOT,text=True))
        self.assertTrue('/' in entries and '/soluciones/' in entries)
        self.assertNotIn('/pulso/',entries)
        self.assertFalse(any('/sectores/' in route for route in entries))
        self.assertNotIn('/soluciones/paneles-solares/', entries)
        self.assertNotIn('/assets/linea-solar.webp',''.join(entries.values()))
        self.assertNotIn('/assets/sector-mineria.webp', entries['/'])
        self.assertNotIn('lastmod', invalid)
        self.assertNotIn('otro.invalid',invalid)
        self.assertEqual(invalid.count('a=1&amp;b=2'),1)
        self.assertIn('<lastmod>2026-12-31T16:35:20-05:00</lastmod>', valid)

    def test_imagen_compartida(self):
        for path, doc in self.docs.items():
            with self.subTest(path=path):
                image = doc.meta('og:image')
                self.assertTrue(image.startswith(ORIGIN+'/assets/'))
                self.assertEqual(image, doc.meta('twitter:image'))
                self.assertTrue(doc.meta('twitter:image:alt').strip())
                self.assertEqual(doc.meta('og:image:alt'), doc.meta('twitter:image:alt'))
                photo = doc.graph()['WebPage']['primaryImageOfPage']
                self.assertEqual(photo['contentUrl'], image)
                self.assertEqual(photo['caption'], doc.meta('og:image:alt'))
                size = dimensiones_webp(self.web / urlsplit(image).path.lstrip('/'))
                self.assertEqual((photo['width'], photo['height']), size)
                self.assertEqual(tuple(int(doc.meta('og:image:'+k)) for k in ('width','height')), size)

    def test_identidad_y_referencias_jsonld(self):
        profiles = {'https://www.facebook.com/cicentro/',
                    'https://www.instagram.com/ci_centro/',
                    'https://www.youtube.com/@cicentrocombustibles3167'}
        def objects(value):
            if isinstance(value, dict):
                yield value
                value = value.values()
            elif not isinstance(value, list):
                return
            for child in value:
                yield from objects(child)
        for path, doc in self.docs.items():
            with self.subTest(path=path):
                data = json.loads(doc.root.find('.//script[@type="application/ld+json"]').text)
                self.assertEqual(data['@context'], 'https://schema.org')
                graph = doc.graph()
                ids = [node['@id'] for node in data['@graph']]
                self.assertEqual(len(ids), len(set(ids)))
                for node in objects(data):
                    if set(node) == {'@id'}:
                        self.assertIn(node['@id'], ids)
                org = graph['Organization']
                self.assertCountEqual(org['sameAs'], profiles)
                self.assertEqual(org['url'], ORIGIN+'/')
                self.assertTrue((self.web / urlsplit(org['logo']).path.lstrip('/')).is_file())
                contact = org['contactPoint']
                self.assertEqual(contact['telephone'], org['telephone'])
                self.assertIn(urlsplit(contact['url']).path, self.docs)
                if 'Article' in graph:
                    author = graph['Article']['author']
                    for key in ('@id', '@type', 'name', 'url'):
                        self.assertEqual(author[key], org[key])

    def test_relaciones_y_articulos(self):
        articles = set()
        for path, doc in self.docs.items():
            with self.subTest(path=path):
                graph = doc.graph()
                page = graph['WebPage']
                org = graph['Organization']
                self.assertEqual(org['contactPoint']['email'],'lidercomercial@cicentro.com.co')
                self.assertEqual(org['name'], doc.meta('og:site_name'))
                self.assertEqual(org['legalName'],'Comercializadora Industrial Centro S.A.S.')
                for key in ('name','alternateName'):
                    self.assertEqual(org[key], graph['WebSite'][key])
                if 'BreadcrumbList' in graph:
                    trail=graph['BreadcrumbList']['itemListElement']
                    nav=doc.main.find('.//nav[@aria-label="Ruta de navegación"]')
                    self.assertEqual([e['name'] for e in trail],
                                     [visible(x) for x in nav if x.tag in ('a','b')])
                self.assertEqual(page['publisher']['@id'], org['@id'])
                self.assertEqual(page['isPartOf']['@id'], graph['WebSite']['@id'])
                self.assertEqual(page['description'], doc.meta('description'))
                if 'Service' in graph:
                    self.assertEqual(page['mainEntity']['@id'], graph['Service']['@id'])
                    self.assertEqual(graph['Service']['provider']['@id'], org['@id'])
                    self.assertEqual(graph['Service']['mainEntityOfPage']['@id'],page['@id'])
                    self.assertEqual(graph['Service']['name'],visible(doc.main.find('.//h1')))
                    if path.startswith('/sectores/'):
                        self.assertIn(graph['Service']['audience']['name'],visible(doc.main))
                if 'FAQPage' in graph:
                    self.assertEqual(page['hasPart']['@id'], graph['FAQPage']['@id'])
                    self.assertIsNotNone(doc.main.find('.//*[@id="preguntas"]'))
                if 'Article' in graph:
                    articles.add(path)
                    article = graph['Article']
                    self.assertEqual(article['headline'], visible(doc.main.find('.//h1')))
                    self.assertEqual(article['author']['@id'], org['@id'])
                    self.assertEqual(article['mainEntityOfPage']['@id'], page['@id'])
                    self.assertEqual(article['@id'], page['mainEntity']['@id'])
                    self.assertEqual(doc.meta('og:type'), 'article')
                    self.assertIn(urlsplit(article['image']).path, [img.get('src') for img in doc.main.iter('img')])
        self.assertEqual(articles, {'/guias/solicitar-acpm-para-obra/', '/guias/conciliar-entregas/',
                                    '/empresa/calidad-y-seguridad/'})

    def test_decision_y_cotizacion(self):
        lines = set()
        for path, entry in self.catalog['pages'].items():
            key = entry.get('service')
            if not key:
                continue
            lines.add(key)
            block = self.docs[path].main.find('.//section[@class="pitch"]')
            self.assertIsNotNone(block)
            question, detail, label = DECISIONES[key]
            self.assertEqual(visible(block.find('.//h2')), question)
            self.assertEqual(visible(block.find('.//p')), detail)
            self.assertEqual(visible(block.find('.//a')), label)
            self.assertEqual(block.find('.//a').get('href'), '/cotizar/?linea='+key)
        self.assertSetEqual(lines, set(DECISIONES))
        guide = self.docs['/guias/solicitar-acpm-para-obra/'].main
        self.assertIsNotNone(guide.find('.//a[@href="/cotizar/?linea=acpm"]'))

    def test_zonas_publicas(self):
        for path, doc in self.docs.items():
            with self.subTest(path=path):
                keys = [x.get('data-track') for x in doc.root.iterfind('.//*[@data-track]')]
                self.assertEqual(len(keys), len(set(keys)))
                self.assertLessEqual(len(keys), 60)
                self.assertTrue(all(re.fullmatch('[a-z][a-z0-9-]{0,47}',k) for k in keys))
                self.assertIsNone(doc.root.find('.//form//*[@data-track]'))
                if path in ('/pulso/','/cotizar/','/cobertura/','/privacidad/','/legal/'):
                    self.assertFalse(keys)
                else:
                    self.assertIn('cabecera', keys)
                    self.assertIn('cotizar-menu', keys)

    @unittest.skipUnless(shutil.which('php'), 'Requiere PHP con DOM')
    def test_edicion_y_vista_previa(self):
        # Ejecuta el mismo renderizador de producción, sin conexión de BD y con
        # un estado de publicación sintético. No se inicializan sesiones ni correo.
        if 'dom' not in subprocess.check_output(['php','-m'],text=True).splitlines():
            self.skipTest('Falta la extensión DOM de PHP')
        code = r"""
        require 'production/cms.php';
        $db=true;$cfg=['indexed'=>true,'pqr'=>'https://pruebas.invalid/pqr'];$route=$argv[2];$mode=$argv[3];
        $catalog=json_decode(file_get_contents($argv[1].'/catalog.json'),true,32,JSON_THROW_ON_ERROR);
        $s=['modules'=>array_fill_keys(array_keys($catalog['modules']),true),'pages'=>[]];
        foreach ($catalog['pages'] as $p=>$item) $s['pages'][$p]=['on'=>true];
        $s['pages']['/cotizar/']['on']=false;
        $s['pages'][$route]['fields']=['title'=>'Industria & energía','lead'=>'Una consulta de prueba con tildes.'];
        echo cms_html($route,file_get_contents($argv[1].$route.'index.html'),$catalog,$s,$mode);
        """
        for path, kind, label in [('/soluciones/paneles-solares/','Service','name'),
                                  ('/guias/conciliar-entregas/','Article','headline')]:
            for mode in ('draft',''):
                with self.subTest(path=path, mode=mode):
                    out = subprocess.run(['php','-r',code,str(self.web),path,mode],
                                         cwd=ROOT, check=True, capture_output=True, text=True)
                    temp = self.web.parent/'editor.html'
                    temp.write_text(out.stdout)
                    doc = Document(temp)
                    graph = doc.graph()
                    self.assertEqual(doc.meta('twitter:title'), doc.meta('og:title'))
                    self.assertEqual(doc.meta('twitter:description'), doc.meta('description'))
                    self.assertEqual(graph[kind][label], 'Industria & energía')
                    self.assertEqual(graph[kind][label], graph['WebPage']['name'])
                    self.assertEqual(graph[kind]['description'], doc.meta('description'))
                    self.assertEqual('noindex' in doc.meta('robots'), bool(mode))
                    self.assertIsNone(doc.main.find('.//section[@class="pitch"]'))


if __name__ == '__main__':
    unittest.main()
