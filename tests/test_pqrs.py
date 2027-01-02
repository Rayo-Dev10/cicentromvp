"""Verificación con respuestas simuladas y sin envío de datos fuera del proceso."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ROOT = Path(__file__).resolve().parents[1]
PQR = ROOT / 'pqrs'
URL = 'https://prueba.invalid/pqr/'
HTML = (PQR / 'index.html').read_text(encoding='utf-8')
RECEIPT = {'id': 'CIC-20261230-A1B2C3D4', 'fecha': '2026-12-30 08:14:00'}
ESTABLE = ROOT / 'tests/pqrs_estable.cjs'


def paquete_estable():
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / 'estable'
        subprocess.run([sys.executable, '-B', str(PQR / 'instalar.py'), str(dest), '--estable'],
                       check=True, stdout=subprocess.DEVNULL)
        return {p.relative_to(dest).as_posix(): p.read_bytes() for p in dest.rglob('*') if p.is_file()}


def radicar_local(datos):
    return json.loads(subprocess.run(['node', str(ESTABLE), '--desde-formulario'],
                                    input=json.dumps(datos), text=True, check=True,
                                    stdout=subprocess.PIPE).stdout)


class Backend(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Requiere Node.js')
    def test_apps_script(self):
        subprocess.run(['node', str(ROOT / 'tests/pqrs_simulador.cjs')], check=True)
        subprocess.run(['node', str(ESTABLE)], check=True)

    def test_paquete_estable(self):
        archivos = paquete_estable()
        self.assertEqual(set(archivos), {'AppsScript/Codigo.gs', 'AppsScript/index.html', 'cicentro-pqrs/web/index.html'})
        self.assertEqual(archivos['AppsScript/Codigo.gs'], (PQR / 'estable/Codigo.gs').read_bytes())
        html = archivos['cicentro-pqrs/web/index.html']
        self.assertEqual(archivos['AppsScript/index.html'], html)
        self.assertIn(b'<main data-pqrs="3-ticket">', html)
        self.assertNotIn(b'script.google.com', html)
        self.assertNotIn(b'nonce=', html)
        if shutil.which('php'):
            adapt = subprocess.run(['php','-r','require "production/pqrs.php";echo pqrs_copy(stream_get_contents(STDIN));'],
                                   cwd=ROOT, input=html, capture_output=True,check=True)
            self.assertEqual(adapt.stdout, html)

    def test_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for nuevo in (True, False):
                dest = out / str(nuevo)
                subprocess.run([sys.executable, '-B', str(PQR / 'instalar.py'), str(dest)] + (['--nuevo'] if nuevo else []), check=True, stdout=subprocess.DEVNULL)
                web = dest / 'cicentro-pqrs/web'
                self.assertEqual((web / 'enviar.php').exists(), nuevo)
                self.assertEqual((web / 'index.html').read_bytes(), (dest / 'AppsScript/index.html').read_bytes())
                self.assertFalse((web / 'Codigo.gs').exists())
                self.assertFalse((web / 'pqrs-exec.txt').exists())


@unittest.skipUnless(sync_playwright, 'Requiere Playwright y Chromium')
class Frontend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(executable_path=os.getenv('CI_QA_CHROMIUM'))
        cls.addClassCleanup(cls.browser.close)

    def local(self, src=HTML, *, js=True, responses=None, width=390):
        page = self.browser.new_page(viewport={'width':width,'height':800}, java_script_enabled=js)
        self.addCleanup(page.close)
        page.set_default_timeout(2500)
        self.posts, self.unknown = [], []
        self.errors = []
        page.on('pageerror', lambda e: self.errors.append(str(e)))
        def fulfill(r):
            if r.request.url == URL and r.request.method == 'GET':
                return r.fulfill(status=200, content_type='text/html; charset=utf-8', body=src.replace('<script>', '<script nonce="fixture">'),
                                 headers={'Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; script-src 'nonce-fixture'; form-action 'self'"})
            if r.request.url == URL+'enviar.php' and r.request.method == 'POST':
                self.posts.append(r.request.post_data_json)
                result = responses.pop(0) if responses else RECEIPT
                if callable(result):
                    result = result(self.posts[-1])
                return r.fulfill(status=503 if not result else 200, content_type='application/json', body=json.dumps(result))
            self.unknown.append(r.request.url)
            return r.abort()
        page.route('**/*', fulfill)
        page.goto(URL)
        return page

    def assert_guard(self, page):
        self.assertTrue(page.locator('form').is_hidden())
        self.assertTrue(page.locator('[name=descripcion]').is_disabled())
        self.assertEqual(page.locator('form').get_attribute('method'), 'post')
        if page.locator('#alternate').count():
            self.assertTrue(page.locator('#alternate a[href="https://cicentro.com.co/atencion/"]').is_visible())
            self.assertIn('activa JavaScript',page.locator('#alternate').inner_text())
        else:
            self.assertTrue(page.locator('#pqrs-alternate a[href^="mailto:lidercomercial@"]').is_visible())
        self.assertFalse(self.posts or self.unknown)

    def test_blocked_scripts(self):
        self.assert_guard(self.local(js=False))
        self.assert_guard(self.local(HTML.replace('<script>', '<script>throw Error("simulado");')))
        p = self.local(width=320)
        self.assertTrue(p.locator('form').is_visible())
        self.assertFalse(p.evaluate('document.documentElement.scrollWidth>innerWidth'))
        self.assertFalse(self.errors)

    @unittest.skipUnless(shutil.which('php'), 'Requiere PHP')
    def test_legacy(self):
        src = ('<html><main><form novalidate><textarea name="descripcion"></textarea>'
               '<button id="next">Continuar</button></form></main>'
               '<script>document.querySelector("form").onsubmit=e=>e.preventDefault()</script></html>')
        def adapt(s):
            return subprocess.run(['php','-r','require "production/pqrs.php";echo pqrs_copy(stream_get_contents(STDIN));'],
                                  cwd=ROOT, input=s, capture_output=True,text=True,check=True).stdout
        html = adapt(src)
        self.assert_guard(self.local(html, js=False))
        self.assert_guard(self.local(html.replace('<script>', '<script>throw Error("simulado");')))
        p = self.local(html)
        self.assertTrue(p.locator('form').is_visible())
        self.assertTrue(p.locator('[name=descripcion]').is_enabled())
        p.locator('#next').click()
        self.assertFalse(self.posts or self.unknown or self.errors)
        self.assertEqual(adapt(HTML), HTML)

    def fill(self, p, phone=False):
        p.locator('#types input').first.check()
        p.locator('#areas input').first.check()
        p.locator('[name=fecha]').fill('2020-01-01')
        p.locator('[name=descripcion]').fill('Texto sintético')
        p.locator('[name=respuesta]').fill('Recibir respuesta')
        p.locator('#next').click()
        p.locator('[name=solicitante]').fill('Prueba')
        self.assertTrue(p.locator('[name=razon]').is_hidden())
        if phone:
            p.locator('[name=medio]').select_option(label='Llamada telefónica')
            p.locator('[name=telefono]').fill('55555555')
            self.assertTrue(p.locator('[name=correo]').is_hidden())
        else:
            p.locator('[name=medio]').select_option(label='Correo electrónico')
            p.locator('[name=correo]').fill('prueba@example.invalid')
            self.assertTrue(p.locator('[name=telefono]').is_hidden())
        p.locator('#next').click()
        p.locator('[name=acepto]').check()
        p.locator('#next').click()

    @unittest.skipUnless(shutil.which('node'), 'Requiere Node.js')
    def test_formulario_estable_con_apps_script_31(self):
        src = paquete_estable()['cicentro-pqrs/web/index.html'].decode()
        claves = set()
        for medio in ('Correo electrónico', 'Llamada telefónica', 'Otro'):
            with self.subTest(medio=medio):
                empresa = medio == 'Otro'
                responses = [None, radicar_local]
                if empresa:
                    responses.insert(0,{'error':'Adjunte un PDF, JPG o PNG válido.'})
                p = self.local(src, responses=responses, width=320)
                self.assertFalse(p.evaluate('document.documentElement.scrollWidth>innerWidth'))
                aviso = 'https://cicentro.com.co/privacidad/'
                self.assertEqual(p.locator('#privacy-intro a:visible').get_attribute('href'), aviso)
                self.assertLess(src.index('id="privacy-intro"'), src.index('id="types"'))
                p.locator('#types input').first.check()
                for area in ['Comercial','Facturación y cartera']:
                    p.locator('#areas input[value="'+area+'"]').check()
                p.locator('[name=fecha]').fill('2020-01-01')
                p.locator('[name=descripcion]').fill('TEXTO_PRIVADO')
                p.locator('[name=respuesta]').fill('Recibir respuesta')
                if empresa:
                    p.locator('[name=archivo]').set_input_files({
                        'name':'prueba.pdf','mimeType':'application/pdf','buffer':b'%PDF-1.4\n%%EOF'
                    })
                p.locator('#next').click()
                p.locator('[name=solicitante]').fill('Persona de prueba')
                if empresa:
                    p.locator('[name=representa]').check()
                    p.locator('[name=razon]').fill('Empresa de prueba')
                p.locator('[name=medio]').select_option(label=medio)
                if medio == 'Otro':
                    p.locator('[name=otroMedio]').fill('Canal de prueba')
                for name, value in [('documento','0000000'),('correo','local@example.invalid'),('telefono','55555555')]:
                    campo = p.locator('[name='+name+']')
                    self.assertTrue(campo.is_visible() and campo.evaluate('n=>n.required'))
                    p.locator('#next').click()
                    self.assertTrue(campo.is_visible())
                    campo.fill(value)
                p.locator('#next').click()
                self.assertIn('55555555',p.locator('#summary').inner_text())
                self.assertIn('local@example.invalid',p.locator('#summary').inner_text())
                self.assertIn('CI-2027-01-01',p.locator('#consent-note').inner_text())
                self.assertIn('no incluye publicidad',p.locator('#consent-note').inner_text())
                self.assertEqual(p.locator('#consent-note a:visible').get_attribute('href'),aviso)
                aceptar = p.locator('[name=acepto]')
                self.assertFalse(aceptar.is_checked())
                p.locator('#next').click()
                self.assertFalse(self.posts)
                aceptar.check()
                p.locator('#back').click()
                p.locator('#next').click()
                self.assertFalse(aceptar.is_checked())
                aceptar.check()
                p.locator('#next').click()
                if empresa:
                    p.locator('#error').wait_for()
                    self.assertIn('Elige un PDF',p.locator('#error').inner_text())
                    self.assertTrue(p.locator('#back').is_enabled())
                    self.assertTrue(p.locator('#retry-help').is_hidden())
                    self.posts.clear()
                    p.locator('#next').click()
                p.locator('#retry-help').wait_for()
                self.assertTrue(p.locator('#back').is_disabled())
                self.assertFalse(p.evaluate('Object.values(sessionStorage)'))
                p.locator('#next').click()
                p.locator('article').wait_for()
                self.assertEqual(len(self.posts),2)
                d = self.posts[0]
                self.assertEqual(d,self.posts[1])
                self.assertEqual(d['razon'],'Empresa de prueba' if empresa else 'Persona de prueba')
                self.assertEqual(d['procesos'],'Comercial|Facturación y cartera')
                self.assertEqual(d['conArchivo'],'si' if empresa else 'no')
                self.assertEqual(d['acepto'],'si')
                self.assertRegex(d['clave'],r'^01--[a-f0-9]{32}$')
                self.assertNotIn(d['clave'],claves)
                claves.add(d['clave'])
                referencia = p.locator('#radicado').inner_text()
                self.assertRegex(referencia,r'^CIC-20261231-[A-F0-9]{8}$')
                self.assertNotIn('12:00',p.locator('#stamp').inner_text())
                with p.expect_download() as pending:
                    p.locator('#save-ticket').click()
                self.assertEqual(pending.value.suggested_filename,'Comprobante-'+referencia+'.pdf')
                self.assertTrue(pending.value.path().read_bytes().startswith(b'%PDF-'))
                p.reload()
                self.assertTrue(p.locator('form').is_visible())
                self.assertFalse(self.unknown or self.errors)

    def test_receipt(self):
        p=self.local()
        self.fill(p)
        p.locator('article').wait_for()
        self.assertEqual(p.locator('#radicado').inner_text(),RECEIPT['id'])
        stamp=p.locator('#stamp').inner_text()
        self.assertIn('30/12/2026',stamp)
        self.assertRegex(stamp,r'\b0?8:14:00\b')
        self.assertEqual(self.posts[0]['telefono'],'')
        self.assertEqual(self.posts[0]['correo'],'prueba@example.invalid')
        self.assertEqual(self.posts[0]['procesos'],'Comercial')
        self.assertFalse(self.unknown or self.errors)

    def test_ticket_mobile_and_print_button(self):
        for width in (320,390):
            with self.subTest(width=width):
                p=self.local(width=width)
                self.fill(p)
                p.locator('article').wait_for()
                self.assertFalse(p.evaluate('document.documentElement.scrollWidth>innerWidth'))
                for part in [p.locator('article'),p.locator('#radicado'),p.locator('#stamp'),
                             p.locator('#print-ticket'),p.locator('#save-ticket'),p.locator('#ticket-sheet')]:
                    self.assertTrue(part.is_visible())
                    box=part.bounding_box()
                    self.assertIsNotNone(box)
                    self.assertGreaterEqual(box['x'],-1)
                    self.assertLessEqual(box['x']+box['width'],width+1)
                    self.assertTrue(part.evaluate('e=>e.scrollWidth<=e.clientWidth+1 || !e.clientWidth'))
                p.evaluate('window.print=()=>{window.printRequested=true}')
                p.locator('#print-ticket').click()
                p.wait_for_function('window.printRequested===true')
                self.assertEqual(len(self.posts),1)
                self.assertFalse(self.unknown or self.errors)

    def test_ticket_without_server_time(self):
        # Una versión anterior del servidor devuelve únicamente el radicado.
        p=self.local(responses=[{'id':RECEIPT['id']}])
        self.fill(p)
        p.locator('article').wait_for()
        text=p.locator('article').inner_text()
        self.assertIn(RECEIPT['id'],text)
        self.assertNotRegex(text,r'\b\d{1,2}:\d\d\b|01/01/2020|2020-01-01')
        self.assertTrue(p.locator('#print-ticket').is_visible())
        self.assertFalse(self.unknown or self.errors)

    def assert_ticket_pdf(self,pdf,reference,date,clock):
        self.assertTrue(pdf.startswith(b'%PDF-'))
        raw=subprocess.check_output(['pdftotext','-enc','UTF-8','-','-'],input=pdf).decode()
        self.assertEqual(raw.count('\f'),1)
        text=' '.join(raw.split())
        self.assertIn('Solicitud recibida',text)
        self.assertIn('https://cicentro.com.co/pqr/',text)
        self.assertNotIn('lidercomercial@',text)
        self.assertEqual(re.findall(r'CIC-\d{8}-[\dA-F]{8}',text),[reference])
        self.assertIn(date,text)
        if clock:
            self.assertIn(clock,text)
            self.assertIn('Hora de Colombia',text)
        else:
            self.assertNotRegex(text,r'\b\d{1,2}:\d\d\b')
            self.assertIn('Fecha de radicación',text)
        for excluded in ['Texto sintético','Recibir respuesta','prueba@example.invalid',
                         '55555555',self.posts[0]['clave'],'30/12/26','30/12/2026','10:21:26']:
            self.assertNotIn(excluded,text)
        self.assertEqual(len(self.posts),1)
        self.assertFalse(self.unknown or self.errors)

    @unittest.skipUnless(shutil.which('pdftotext'), 'Requiere pdftotext')
    def test_ticket_print_one_page_and_privacy(self):
        for paper,phone,background in [('Letter',False,False),('A4',True,True)]:
            with self.subTest(paper=paper):
                result={'id':'CIC-20270115-90ABCDEF','fecha':'2027-01-15 07:06:04'}
                p=self.local(responses=[result])
                self.fill(p,phone=phone)
                p.locator('article').wait_for()
                pdf=p.pdf(format=paper,print_background=background,display_header_footer=False)
                self.assert_ticket_pdf(pdf,result['id'],'15/01/2027','07:06:04')

    @unittest.skipUnless(shutil.which('pdftotext'), 'Requiere pdftotext')
    def test_ticket_download(self):
        for clock in ('23:59:58',''):
            with self.subTest(clock=clock):
                result={'id':'CIC-20261231-ABCDABCD'}
                if clock:
                    result['fecha']='2026-12-31 '+clock
                p=self.local(responses=[result])
                self.fill(p)
                with p.expect_download() as pending:
                    p.locator('#save-ticket').click()
                download=pending.value
                self.assertEqual(download.suggested_filename,'Comprobante-'+result['id']+'.pdf')
                self.assert_ticket_pdf(download.path().read_bytes(),result['id'],'31/12/2026',clock)
                self.assertTrue(p.locator('#pdf-error').is_hidden())

    def test_recovery(self):
        p=self.local(responses=[None,RECEIPT])
        self.fill(p,phone=True)
        p.locator('#retry-help').wait_for()
        self.assertEqual(self.posts[0]['correo'],'')
        self.assertEqual(p.evaluate('Object.values(sessionStorage)'),[self.posts[0]['clave']])
        p.reload()
        p.locator('#check').click()
        p.locator('article').wait_for()
        self.assertEqual(self.posts[1],{'accion':'consultar','clave':self.posts[0]['clave']})
        self.assertEqual(p.locator('#radicado').inner_text(),RECEIPT['id'])
        self.assertIn('30/12/2026',p.locator('#stamp').inner_text())
        self.assertRegex(p.locator('#stamp').inner_text(),r'\b0?8:14:00\b')
        self.assertFalse(p.evaluate('Object.values(sessionStorage)'))
        self.assertFalse(self.unknown or self.errors)

    def test_interrupted_before_record(self):
        p=self.local(responses=[None,{'estado':'ausente','error':'Pendiente'},RECEIPT])
        self.fill(p)
        p.locator('#retry-help').wait_for()
        p.reload()
        p.locator('#check').click()
        p.locator('#resume').click()
        self.fill(p)
        p.locator('article').wait_for()
        self.assertEqual(len(self.posts),3)
        self.assertEqual(len({x['clave'] for x in self.posts}),1)
        self.assertFalse(self.unknown or self.errors)

    def test_modified_retry(self):
        p=self.local(responses=[None,{**RECEIPT,'cambio':True}])
        self.fill(p)
        p.locator('#retry-help').wait_for()
        p.locator('#back').click()
        p.locator('[name=solicitante]').fill('Texto modificado')
        p.locator('#next').click()
        p.locator('[name=acepto]').check()
        p.locator('#next').click()
        p.locator('#changed').wait_for()
        self.assertEqual(self.posts[0]['clave'],self.posts[1]['clave'])
        self.assertFalse(self.unknown or self.errors)


if __name__=='__main__':
    unittest.main()
