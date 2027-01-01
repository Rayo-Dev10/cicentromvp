"""Prueba local del cotizador de Compras sin tráfico externo, BD ni correo."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import urlsplit

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = 'https://cotizar.invalid'
LINES = ('acpm', 'almacenamiento', 'mantenimiento', 'respaldo', 'solar', 'urea',
         'lubricantes', 'microfiltracion', 'suministros', 'calidad', 'formacion')
PHP = shutil.which('php')
HAS_PHP = bool(PHP and 'mbstring' in subprocess.check_output([PHP, '-m'], text=True))
FORM = dict(empresa='Empresa', nombre='Prueba', email='cotizar@example.invalid',
            autorizacion=True, porConfirmar=True, sector='otro')


def validate(data):
    code = """require 'production/leads.php';
        $body=json_decode(stream_get_contents(STDIN),true,5,JSON_THROW_ON_ERROR);
        try {echo json_encode(leads_document($body), JSON_THROW_ON_ERROR);}
        catch(InvalidArgumentException $e){echo "null";}
    """
    return json.loads(subprocess.check_output([PHP, '-r', code], cwd=ROOT, text=True,
                                             input=json.dumps(data, ensure_ascii=False)))


@unittest.skipUnless(HAS_PHP, 'Requiere PHP con mbstring')
class QuoteAPI(unittest.TestCase):
    def test_grouped_document(self):
        data = dict(FORM,linea='acpm',modalidad='maquina',adicionales=[
            dict(linea='solar',sede='Sede 2',alcance='900 kWh'),
            dict(linea='suministros',notas='A1\t10\nB2\t25')])
        extra = validate(data)['adicionales']
        self.assertEqual(extra[0]['sede'], 'Sede 2')
        self.assertEqual(extra[1]['notas'], 'A1 10\nB2 25')
        for invalid in [[],['solar'],'solar']:
            self.assertIsNone(validate(dict(data,adicionales=invalid)))
        for invalid in [[dict(linea='solar')]*2,[dict(linea='acpm')],[dict(linea='otra')],
                        [dict(linea='asesoria')],[dict(linea='suministros',notas='x'*2501)],
                        [dict(linea='solar',volumen='No aplica')],[dict(linea='solar',sede=['Sede'])]]:
            self.assertIsNone(validate(dict(data,adicionales=invalid)))

    def test_previous_format(self):
        data = validate(dict(FORM, modalidad='maquina'))
        self.assertNotIn('linea', data)
        self.assertEqual(data['volumen'], 'Por definir')
        self.assertEqual(data['modalidad'], 'maquina')

    def test_scope_and_validation(self):
        for line in (*LINES, 'asesoria', 'ingenieria'):
            with self.subTest(line=line):
                data = dict(FORM, linea=line, modalidad='ambas' if line == 'acpm' else line,
                            alcance='Uno', especificacion='Dos')
                self.assertEqual(validate(data)['linea'], line)
                self.assertIsNone(validate(dict(data, modalidad='solar' if line == 'acpm' else 'maquina')))
        solar = dict(FORM, linea='solar', modalidad='solar')
        for changes in (dict(linea='otra'),dict(volumen='Por definir'),dict(frecuencia='Variable'),
                        dict(acceso='Vehículo'),dict(alcance=['abc']),dict(especificacion='x'*121),
                        dict(autorizacion=False),dict(interes='bot'),dict(email='invalido')):
            self.assertIsNone(validate(dict(solar, **changes)), changes)


@unittest.skipUnless(sync_playwright, 'Requiere Playwright y Chromium')
class QuoteBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.site = Path(tmp.name).resolve()
        subprocess.run([sys.executable, '-B', str(ROOT/'build.py'), '--live', '--out', str(cls.site)],
                       check=True, stdout=subprocess.DEVNULL)
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(executable_path=os.getenv('CI_QA_CHROMIUM'))
        cls.addClassCleanup(cls.browser.close)

    def serve(self, route):
        request = route.request
        if request.method == 'POST' and request.url == ORIGIN+'/api/solicitudes':
            self.payloads.append(request.post_data_json)
            self.keys.append(request.headers.get('idempotency-key'))
            self.headers=request.headers
            return route.fulfill(status=201, json={'reference':'CI-1234567890ABCDEF'})
        if request.method != 'GET' or not request.url.startswith(ORIGIN+'/'):
            return route.abort()
        path = (self.site/urlsplit(request.url).path.lstrip('/')).resolve()
        if path.is_dir():
            path /= 'index.html'
        if not path.is_relative_to(self.site) or not path.is_file():
            return route.fulfill(status=404, body='')
        route.fulfill(path=path)

    def setUp(self):
        self.page = self.browser.new_page(reduced_motion='reduce', service_workers='block')
        self.addCleanup(self.page.close)
        self.page.route('**/*', self.serve)
        self.page.set_default_timeout(4000)
        self.errors, self.keys, self.payloads = [], [], []
        self.page.on('pageerror', lambda error: self.errors.append(str(error)))

    def tearDown(self):
        self.assertEqual([], self.errors)

    def field(self, name):
        return self.page.locator('[name="'+name+'"]')

    def send(self,channel=None,previous=False):
        self.field('porConfirmar').check()
        self.page.locator('section:visible button[type=submit]').click()
        for k in ('empresa','nombre','email'):
            self.field(k).fill(FORM[k])
        if channel:
            self.assertEqual(self.field('canal').input_value(),'')
            self.assertFalse(self.field('paginaAnterior').is_visible())
            self.field('canal').select_option(channel)
            self.assertFalse(self.field('paginaAnterior').is_checked())
            if previous:
                self.field('paginaAnterior').check()
            self.assertTrue(self.page.evaluate('document.body.scrollWidth<=innerWidth'))
        self.field('autorizacion').check()
        self.page.locator('section:visible button[type=submit]').click()
        self.page.locator('#cp-send').click()
        self.page.locator('#cp-ref').wait_for()
        self.assertIn('CI-1234567890ABCDEF', self.page.locator('#cp-ref').inner_text())
        self.assertTrue(self.keys[-1])
        data = self.payloads[-1]
        if HAS_PHP:
            self.assertIsNotNone(validate(data), data)
        return data

    def test_source_only_with_consent(self):
        self.page.set_viewport_size(dict(width=320,height=880))
        prev=ORIGIN+'/soluciones/paneles-solares/?origen=privado#texto'
        for selected,share,from_url,expected in [
            (None,False,prev,None),('ia',False,prev,None),
            ('google',True,prev,'/soluciones/paneles-solares/'),
            ('bing',False,prev,None),('copilot',True,prev,'/soluciones/paneles-solares/'),
            ('google_maps',True,ORIGIN+'/pqr/',None),
            ('otro',True,'https://example.invalid/',None)]:
            self.page.goto(ORIGIN+'/cotizar/?linea=solar&canal=google',referer=from_url)
            data=self.send(selected,share)
            self.assertNotIn('canal',data)
            self.assertNotIn('paginaAnterior',data)
            self.assertEqual(self.headers.get('x-ci-canal'),selected and 'CI-CANAL-2027-01-01 '+selected)
            self.assertEqual(self.headers.get('x-ci-pagina'),expected)
            self.assertNotIn('privado',str(self.headers))
            self.assertNotIn('privado',self.page.locator('#cp-summary').text_content())

    def test_quote_by_line(self):
        for i, line in enumerate(LINES):
            with self.subTest(line=line):
                self.page.set_viewport_size(dict(width=(320,390,768,1280)[i%4],height=850))
                self.page.goto(ORIGIN+'/cotizar/?linea='+line+'&sector=industria')
                self.assertEqual(line, self.field('linea').input_value())
                self.assertEqual('industria', self.field('sector').input_value())
                self.assertEqual(self.field('modalidad').is_visible(), line == 'acpm')
                self.assertTrue(self.page.evaluate('document.body.scrollWidth<=innerWidth'))
                self.field('alcance').fill('Detalle específico')
                self.field('especificacion').fill('Cantidad')
                if line == 'acpm':
                    self.field('modalidad').select_option('ambas')
                    self.field('volumen').select_option('Menos de 500')
                data = self.send()
                self.assertEqual(data['linea'], line)
                self.assertEqual(data['sector'], 'industria')
                self.assertEqual(data['modalidad'], 'ambas' if line == 'acpm' else line)
                self.assertEqual(data['alcance'], 'Detalle específico')
                self.assertEqual(data['especificacion'], 'Cantidad')
                self.assertEqual('volumen' in data, line == 'acpm')
                if line == 'solar':
                    self.assertNotRegex(self.page.locator('#cp-summary').text_content().lower(),
                                        r'acpm|galones|tanque|máquina')
        self.assertEqual(len(set(self.keys)), len(LINES))

    def test_retry_after_reload(self):
        attempts=[]
        def dropped(route):
            attempts.append(route.request.headers.get('idempotency-key'))
            route.abort()
        self.page.route(ORIGIN+'/api/solicitudes', dropped,times=1)
        self.page.goto(ORIGIN+'/cotizar/?linea=solar')
        self.field('porConfirmar').check()
        self.page.locator('section:visible button[type=submit]').click()
        for name in ('empresa','nombre','email'):
            self.field(name).fill(FORM[name])
        self.field('autorizacion').check()
        self.page.locator('section:visible button[type=submit]').click()
        self.page.locator('#cp-send').click()
        self.page.locator('#cp-status',has_text='Reintenta').wait_for()
        self.assertNotIn(FORM['email'], self.page.evaluate('JSON.stringify(sessionStorage)'))
        self.page.reload()
        self.send()
        self.assertEqual(attempts,self.keys)
        self.assertIsNone(self.page.evaluate('sessionStorage.getItem("ci.cotizacion.pendiente")'))

    def test_one_reference_for_grouped_purchase(self):
        self.page.set_viewport_size(dict(width=320,height=800))
        self.page.goto(ORIGIN+'/compras/ficha-de-proveedor/?lineas=solar,acpm,suministros')
        self.page.locator('.sup-feedback a').click()
        self.page.locator('#cp-selection').wait_for()
        self.assertEqual(self.field('linea').input_value(),'acpm')
        self.assertEqual(self.page.locator('#cp-additional fieldset').count(), 2)
        self.assertTrue(self.page.evaluate('document.body.scrollWidth<=innerWidth'))
        self.field('alcance').fill('Carga en patio')
        self.page.locator('[data-line="solar"] [data-key="sede"]').fill('Segunda sede')
        self.page.locator('[data-line="suministros"] textarea').fill('Ref 33\t4 cajas')
        data=self.send()
        self.assertEqual(len(self.payloads),1)
        self.assertEqual(data['alcance'],'Carga en patio')
        self.assertEqual(data['adicionales'][0]['sede'],'Segunda sede')
        self.assertEqual(data['adicionales'][1]['notas'],'Ref 33 4 cajas')
        self.assertIn('Segunda sede',self.page.locator('#cp-summary').text_content())
        self.assertIn('Ref 33 4 cajas',self.page.locator('#cp-summary').text_content())

    def test_all_areas_in_one_purchase(self):
        self.page.goto(ORIGIN+'/cotizar/?lineas='+','.join(reversed(LINES)))
        data=self.send()
        self.assertEqual(data['linea'],'acpm')
        self.assertCountEqual([item['linea'] for item in data['adicionales']],LINES[1:])

    def test_default_transfer(self):
        for next_line in ('asesoria','acpm'):
            self.page.goto(ORIGIN+'/cobertura/')
            self.field('municipio').fill('Manizales')
            self.field('departamento').fill('Caldas')
            self.field('frecuencia').select_option('Semanal')
            self.field('acceso').fill('Solo de 11 a 12')
            self.page.locator('form button[type=submit]').click()
            self.page.locator('#cp-linea').wait_for()
            self.assertTrue(self.field('acceso').is_enabled())
            self.assertTrue(self.field('frecuencia').is_enabled())
            self.field('linea').select_option(next_line)
            data=self.send()
            self.assertEqual(data['linea'],next_line)
            self.assertEqual(data['frecuencia'],'Semanal')
            self.assertEqual(data['acceso'],'Solo de 11 a 12')

    def test_transfer_and_edit(self):
        self.page.goto(ORIGIN+'/cobertura/?modalidad=maquina&sector=industria')
        self.field('municipio').fill('Manizales')
        self.field('departamento').fill('Caldas')
        self.page.locator('form button[type=submit]').click()
        self.page.locator('#cp-linea').wait_for()
        self.assertEqual(self.field('linea').input_value(), 'acpm')
        self.assertEqual(self.field('modalidad').input_value(), 'maquina')
        self.assertEqual(self.field('municipio').input_value(), 'Manizales')
        self.assertEqual(self.field('sector').input_value(), 'industria')
        self.field('alcance').fill('Dos máquinas')
        self.field('linea').select_option('solar')
        self.assertEqual(self.field('alcance').input_value(), '')
        self.field('linea').select_option('acpm')
        self.assertEqual(self.field('alcance').input_value(), 'Dos máquinas')
        self.field('linea').select_option('solar')
        data = self.send()
        self.assertEqual(data['linea'], 'solar')
        self.assertNotIn('Dos máquinas', str(data))
        self.assertNotIn('volumen', data)

    def test_legacy_links(self):
        for params, line in [('modalidad=tanque','acpm'),('modalidad=asesoria&ambas=1','acpm'),
                             ('modalidad=ingenieria','ingenieria'),('modalidad=respaldo','respaldo'),
                             ('linea=sin-catalogo','asesoria'),('linea=solar&modalidad=tanque','solar')]:
            self.page.goto(ORIGIN+'/cotizar/?'+params)
            self.assertEqual(self.field('linea').input_value(), line)

    def test_deactivated_line(self):
        page = (self.site/'cotizar/index.html').read_text(encoding='utf-8')
        page = page.replace('<option value="solar">Energía solar</option>', '')
        self.page.route(ORIGIN+'/cotizar/**', lambda route: route.fulfill(
            status=200, content_type='text/html; charset=utf-8', body=page))
        self.page.goto(ORIGIN+'/cotizar/?linea=solar&sector=industria')
        self.assertEqual(self.field('linea').input_value(), 'asesoria')
        self.assertEqual(self.field('sector').input_value(), 'industria')
        self.assertFalse(self.field('modalidad').is_visible())
        self.assertEqual(self.send()['linea'], 'asesoria')


if __name__ == '__main__':
    unittest.main()
