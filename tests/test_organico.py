"""Comprobaciones del catálogo público compilado, sin consultar buscadores externos."""
from collections import deque
import json
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_portafolio import build, Document, ORIGIN, links, visible


class Organico(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name) / 'web'
        build(root, '--live', '--host', ORIGIN)
        catalog = json.loads((root / 'catalog.json').read_text(encoding='utf-8'))
        docs = {path: Document(root / path.strip('/') / 'index.html')
                for path in catalog['pages']}
        cls.public = {path: doc for path, doc in docs.items()
                      if 'noindex' not in doc.meta('robots')}

    def test_profundidad_sin_menu_ni_pie(self):
        """Alcanzar cada destino indexable por enlaces de contenido, sin usar CI Pulso."""
        queue = deque(['/'])
        depth = {'/': 0}
        while queue:
            source = queue.popleft()
            for href in links(self.public[source].main):
                if not href:
                    continue
                url = urlsplit(href)
                if url.netloc and url.netloc != urlsplit(ORIGIN).netloc:
                    continue
                if url.path in self.public and url.path not in depth:
                    depth[url.path] = depth[source] + 1
                    queue.append(url.path)
        self.assertEqual(self.public.keys() - depth.keys(), set())
        self.assertEqual({p: d for p, d in depth.items() if d > 3}, {})

    def test_contacto_identidad_y_texto(self):
        brand = self.public['/'].graph()['Organization']
        descriptions = {}
        for path, doc in self.public.items():
            with self.subTest(path=path):
                self.assertEqual(doc.graph()['Organization'], brand)
                self.assertIn('https://wa.me/' + brand['telephone'].lstrip('+'), links(doc.root))
                self.assertIn('mailto:' + brand['email'], links(doc.root))
                self.assertEqual(len(doc.main.findall('.//h1')), 1)
                self.assertNotIn('lorem ipsum', visible(doc.main).casefold())
                description = doc.meta('description').strip().casefold()
                self.assertTrue(description)
                self.assertNotIn(description, descriptions, descriptions.get(description))
                descriptions[description] = path
        legal = visible(self.public['/legal/'].main)
        self.assertIn(brand['legalName'], legal)
        self.assertIn(brand['taxID'], legal)
        for field in ('addressLocality', 'addressRegion', 'streetAddress'):
            self.assertIn(brand['address'][field], legal)

    def test_espacio_y_prioridad_de_imagenes(self):
        for path, doc in self.public.items():
            with self.subTest(path=path):
                priority = []
                for image in doc.root.iter('img'):
                    self.assertIn('alt', image.attrib, image.get('src'))
                    for axis in ('width', 'height'):
                        self.assertGreater(int(image.get(axis, '0')), 0, image.get('src'))
                    if image.get('fetchpriority') == 'high':
                        self.assertNotEqual(image.get('loading'), 'lazy')
                        priority.append(image.get('src'))
                self.assertLessEqual(len(priority), 1)
                if path == '/':
                    preloads = [n.get('href') for n in doc.root.iter('link')
                                if n.get('rel') == 'preload' and n.get('as') == 'image']
                    self.assertEqual(len(priority), 1)
                    self.assertEqual(preloads, priority)


if __name__ == '__main__':
    unittest.main()
