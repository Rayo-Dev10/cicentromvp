"""Procedencia, licencias y créditos en la salida pública."""
from pathlib import Path
from tempfile import TemporaryDirectory
from html import unescape
import hashlib
import json
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]

class Fotografias(unittest.TestCase):
    def test_archivos_y_creditos(self):
        data=json.loads((ROOT/'src/fotografias.json').read_text())
        paths={row['ruta'] for row in data}
        self.assertEqual(len(paths),len(data))
        self.assertEqual({p.name for p in (ROOT/'dist/assets').glob('sector-*.webp')},
                         {Path(p).name for p in paths if Path(p).name.startswith('sector-')})
        with TemporaryDirectory() as tmp:
            subprocess.run([sys.executable,'-B',str(ROOT/'build.py'),'--live','--tienda-cms','--out',tmp],check=True)
            root=Path(tmp)
            legal=unescape((root/'legal/index.html').read_text())
            self.assertIn('id="fotografias"',legal)
            self.assertIn('/legal/#fotografias',(root/'index.html').read_text())
            pages=''.join(p.read_text() for p in root.rglob('*.html'))
            catalog=json.loads((root/'catalog.json').read_text())
            self.assertIn(catalog['pages']['/']['newsCover'],pages)
            for row in data:
                with self.subTest(ruta=row['ruta']):
                    self.assertTrue(all(row[k] for k in ['autor','titulo','fuente','licencia','alt','ajustes']))
                    pic=(root/'assets'/Path(row['ruta']).name)
                    self.assertEqual(pic.read_bytes()[8:12],b'WEBP')
                    src='/assets/'+pic.name
                    if src in pages:
                        self.assertNotIn(src+'"',pages)
                        self.assertIn(src+'?v='+hashlib.sha256(pic.read_bytes()).hexdigest()[:12],pages)
                    if row['licencia']=='Archivo institucional':continue
                    for key in ['fuente','licencia_url']:
                        self.assertTrue(row[key].startswith('https://'))
                        self.assertIn('href="'+row[key]+'"',legal)
                    self.assertIn(row['autor'],legal)
                    self.assertIn(row['titulo'],legal)
            self.assertNotIn('suministros.cicentro.co/',legal)
