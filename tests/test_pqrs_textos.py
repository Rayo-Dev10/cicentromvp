"""Las instrucciones públicas deben coincidir con los controles de seguimiento."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SeguimientoPublico(unittest.TestCase):
    def test_consulta_por_radicado(self):
        formulario = (ROOT / 'pqrs/index.html').read_text(encoding='utf-8')
        self.assertIn('id="tracking-code"', formulario)
        boton = re.search(r'id="tracking-go"[^>]*>([^<]+)', formulario)[1]
        with tempfile.TemporaryDirectory() as tmp:
            canal = 'https://pqrs.example.invalid/'
            subprocess.run([sys.executable, '-B', str(ROOT / 'build.py'), '--live',
                            '--tienda-cms', '--pqr-url', canal, '--out', tmp], check=True)
            paginas = Path(tmp)
            atencion = (paginas / 'atencion/index.html').read_text(encoding='utf-8')
            privacidad = (paginas / 'privacidad/index.html').read_text(encoding='utf-8')
            banda = atencion.split('class="wrap pqr-band" data-module="pqr"')[1].split('</section>')[0]
            aviso = privacidad.split('<section id="pqrs"')[1].split('</section>')[0]
            for bloque in (banda, aviso):
                self.assertIn(f'«{boton}»', bloque)
                self.assertIn(f'<a data-module="pqr" href="{canal}"', bloque)
                self.assertNotIn('mailto:', bloque)
            self.assertIn('si ya se resolvió', banda.lower())
            self.assertIn('fecha y hora', banda.lower())
            self.assertIn('<span data-module="pqr">', aviso)
            for archivo in paginas.rglob('*.html'):
                texto = archivo.read_text(encoding='utf-8').lower()
                self.assertNotIn('envía tu radicado a', texto)
                self.assertNotIn('si ya tienes un radicado, escribe', texto)


if __name__ == '__main__':
    unittest.main()
