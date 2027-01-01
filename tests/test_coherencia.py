"""Comprueba decisiones editoriales en contexto, además de la licencia del archivo."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
class Contextos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder=Path(tmp.name)
        subprocess.run([sys.executable,'-B',str(ROOT/'build.py'),'--live','--tienda-cms','--out',tmp.name],check=True)

    def main(self,path):
        html=(self.folder/path/'index.html').read_text()
        return html.split('<main',1)[1].split('</main>',1)[0]

    def test_ejemplos_conciliables(self):
        html=self.main('como-entregamos')
        for i in range(1,4):
            etapa=html.split('id="etapa-'+str(i)+'"',1)[1].split('</article>')[0]
            self.assertIn('Ejemplo',etapa)
            self.assertNotIn('<img',etapa)
        for page in [html,self.main('guias/conciliar-entregas'),self.main('experiencia')]:
            for code in ('EX-04','EX-12','T-101','T-102','R-40','90,00','145,00','235,00'):
                self.assertIn(code,page)
            self.assertNotIn('/assets/tirilla.webp',page)
        self.assertNotIn('T-101',self.main('pulso'))

    def test_casos_por_operacion(self):
        for sector,slug,pic in [('mineria','cargue-y-acarreo','sector-mineria'),
                                ('infraestructura','compactacion','sector-infraestructura'),
                                ('obra-civil','mezcla-de-concreto','campo-obra-civil')]:
            html=self.main('sectores/'+sector)
            row=html.split('href="/experiencia/#'+slug+'"',1)[1].split('</a>',1)[0]
            self.assertIn('/assets/'+pic+'.webp',row)
        agro=self.main('sectores/agro').split('id="aplicacion-acpm"',1)[1].split('</article>',1)[0]
        self.assertNotIn('maquina.webp',agro)
        self.assertIn('apoyo-agro.webp',agro)
        self.assertNotIn('operador.webp', self.main('experiencia'))
        self.assertIn('apoyo-energia.webp',self.main('sectores/energia').split('id="aplicacion-respaldo"',1)[1].split('</article>',1)[0])

    def test_fotos_contextuales_y_creditos(self):
        for path,fragment,pic in [
                ('agro','acpm','apoyo-agro'),('energia','respaldo','apoyo-energia'),
                ('infraestructura','acpm','ruta')]:
            sector=self.main('sectores/'+path)
            card=sector.split('id="aplicacion-'+fragment+'"',1)[1].split('</article>',1)[0]
            self.assertIn('/assets/'+pic+'.webp?v=',card)
            self.assertNotIn('alt=""',card.split('<img',1)[1].split('>',1)[0])
            self.assertNotIn('/assets/'+pic+'.webp',sector.split('id="compras-sector"',1)[0])
        legal=self.main('legal')
        if 'dvidshub.net' in legal:
            self.assertIn('does not imply or constitute DoW endorsement.',legal)
        self.assertIn('No identifican a nuestros clientes',legal)
