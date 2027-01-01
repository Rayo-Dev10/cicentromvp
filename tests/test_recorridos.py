"""Recorre las vistas compiladas sin acceso a la red ni envío de datos."""
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
import unittest,os,subprocess,sys,tempfile
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright=None

REPO=Path(__file__).resolve().parents[1]
HOST='https://sitio.invalid'


@unittest.skipUnless(sync_playwright,'Requiere Chromium')
class Recorridos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder=Path(tmp.name)
        subprocess.run([sys.executable,'-B',str(REPO/'build.py'),'--live','--out',tmp.name],check=True,stdout=subprocess.DEVNULL)
        pw=sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser=pw.chromium.launch(executable_path=os.environ.get('CI_QA_CHROMIUM'))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.p=self.browser.new_page(viewport={'width':390,'height':800},reduced_motion='reduce',locale='es-CO')
        self.addCleanup(self.p.close)
        self.p.set_default_timeout(4000)
        def local(route):
            u=urlsplit(route.request.url)
            if u.hostname!='sitio.invalid' or route.request.method!='GET':return route.abort()
            f=self.folder/u.path.lstrip('/')
            if f.is_dir():f=f/'index.html'
            if not f.is_file():return route.abort()
            route.fulfill(path=f,content_type='text/html; charset=utf-8' if f.name=='index.html' else None)
        self.p.route('**/*',local)

    def test_privacidad_movil(self):
        p=self.p
        p.set_viewport_size({'width':320,'height':680})
        calls=[]
        p.on('request',lambda r:calls.append(urlsplit(r.url).path))
        for page in ['legal','privacidad']:
            p.goto(HOST+'/'+page+'/')
            self.assertLessEqual(p.evaluate('document.documentElement.scrollWidth'),320,page)
        p.evaluate("""localStorage.setItem('ci-medicion',JSON.stringify({aviso:'1',eleccion:'si'}))""")
        p.locator('#ci-rechazar').click()
        self.assertEqual(p.evaluate("JSON.parse(localStorage.getItem('ci-medicion')).eleccion"),'no')
        self.assertIn('rechazada',p.locator('#ci-eleccion').inner_text())
        self.assertNotIn('/api/analitica',calls)
        self.assertNotIn('/assets/analitica.js',calls)

    def test_sector_y_detalle(self):
        p=self.p
        total=0
        for folder in sorted((self.folder/'sectores').iterdir()):
            if not folder.is_dir():continue
            p.goto(HOST+'/sectores/'+folder.name+'/')
            pairs=p.locator('article[id^=aplicacion-]').evaluate_all(
                "els=>els.map(n=>[n.id.substring(11),n.querySelector('h3 a').href])")
            for line,url in pairs:
                p.goto(url)
                for sel in ['.userlinks a.navbtn','.pf-hero a.btn']:
                    q=parse_qs(urlsplit(p.locator(sel).first.get_attribute('href')).query)
                    self.assertEqual((q.get('sector'),q.get('linea')),([folder.name],[line]))
                total+=1
        self.assertEqual(total,44)

    def test_historial_y_guias(self):
        p=self.p
        p.goto(HOST+'/sectores/')
        p.select_option('#pf-sector-filter','solar')
        self.assertIn('linea=solar',p.locator('.userlinks a.navbtn').get_attribute('href'))
        p.locator('.si-item:visible').first.click()
        p.go_back()
        p.wait_for_function("document.querySelectorAll('.si-item:not([hidden])').length===4")
        self.assertEqual(p.locator('#pf-sector-filter').input_value(),'solar')
        p.goto(HOST+'/guias/')
        for line,active in [('solar','solar'),('acpm','acpm'),('acpm','solar')]:
            p.locator('#guia-'+line+' summary').click()
            p.wait_for_function("""active => location.hash === '#guia-'+active &&
                document.querySelector('#guia-'+active).open &&
                new URL(document.querySelector('.userlinks a.navbtn').href).searchParams.get('linea') === active""",arg=active)
        self.assertIn('#guia-solar',p.url)
        p.goto(HOST+'/experiencia/')
        self.assertTrue(p.locator('.field-tabs').is_visible())
        p.goto(HOST+'/')
        self.assertTrue(p.locator('[data-logo-next]').is_visible())
        p.click('[data-logo-next]')
        self.assertGreater(p.locator('.brand-window').evaluate('e=>e.scrollLeft'),0)

if __name__=='__main__':unittest.main()
