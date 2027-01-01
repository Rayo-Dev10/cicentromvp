"""Mapa agregado. Solo usa datos sintéticos, 127.0.0.1 y MariaDB temporal.

CI_QA_MYSQL_PORT=3542 CI_QA_CHROMIUM=/tmp/chromium python -B tests/test_mapa.py -v
"""
import base64
import json
import os
import re
import shutil
import unittest

import test_analitica as base

API='/api/mapa'
ADMIN='/admin/analitica'
SQL=r"""
$db->exec("USE $schema");
$db->exec("SET time_zone='-05:00'");
date_default_timezone_set('America/Bogota');
$cfg=['origin'=>'https://cicentro.com.co','app'=>'site','key'=>getenv('CI_QA_TOKEN')];
function q(string $sql,array $args=[]): PDOStatement {
    global $db;$s=$db->prepare($sql);$s->execute($args);return $s;
}
require 'app/analitica.php';
require 'app/mapa.php';
"""


@unittest.skipUnless(base.PORT,'Se requiere CI_QA_MYSQL_PORT para crear una base temporal.')
class Mapa(unittest.TestCase):
    sql=classmethod(base.Analitica.sql.__func__)
    query=classmethod(base.Analitica.query.__func__)
    req=base.Analitica.req

    @classmethod
    def setUpClass(cls):
        base.Analitica.setUpClass.__func__(cls)
        for f in ['mapa.js','mapa.css']:
            shutil.copy(base.ROOT/'production'/f,cls.folder/'assets')
        shutil.copy(base.ROOT/'production'/'mapa.php',cls.folder/'app')
        router=base.ROUTER.replace('$local=true;', """$local=true;
require 'app/mapa.php';
if($path==='/api/mapa') mapa_api();
""").replace('<section data-track="productos"','<div data-track="calculadora-precios">Precio</div><section data-track="productos"')
        (cls.folder/'router.php').write_text(router)
        cls.sql(SQL+'mapa_instalar();')

    def setUp(self):
        self.sql(SQL+"""q("DELETE FROM mapa_semanal");q("UPDATE mapa_control SET revision=1,enabled=1,total=0,week_start=NULL");""")

    def ticket(self):
        return re.search('data-mapa="([^"]+)"',self.req('/')[1])[1]

    def send(self,data,**headers):
        return self.req(API,data,**{'X-CI-Mapa':'1',**headers})[0]

    def test_01_browser(self):
        if not os.getenv('CI_QA_CHROMIUM'):
            self.skipTest('Sin Chromium local')
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['CI_QA_CHROMIUM'],args=['--no-sandbox'])
            page=browser.new_page(extra_http_headers={'X-QA':self.token},user_agent='Mozilla/5.0 Chrome/130 Safari/537')
            page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(self.origin+'/') else r.abort())
            sent=[]
            page.on('request',lambda r:sent.append(r) if r.url==self.origin+API else None)
            page.goto(self.origin+'/')
            self.assertIsNone(page.evaluate("localStorage.getItem('ci-medicion')"))
            page.get_by_text('Privado').click()
            page.get_by_text('Precio').click()
            page.get_by_text('Paneles').press('Enter')
            page.get_by_text('Paneles').evaluate('e=>e.click()')
            self.assertEqual(sent,[])
            with page.expect_response(lambda res:res.url==self.origin+API,timeout=5000) as got:
                page.get_by_text('Paneles').click()
            req=got.value.request
            self.assertEqual(req.all_headers().get('origin'),self.origin)
            self.assertNotIn('referer',req.all_headers())
            self.assertNotIn('cookie',req.all_headers())
            self.assertEqual(got.value.status,204)
            self.assertEqual(len(req.post_data_json),4)
            self.assertEqual(req.post_data_json[1:3],[0,'a'])
            self.assertNotIn('Paneles',req.post_data)
            self.assertIsNone(page.evaluate("localStorage.getItem('ci-medicion')"))
            page.get_by_text('Productos').click()
            self.assertEqual(len(sent),1)
            page.evaluate("""localStorage.setItem('ci-medicion',JSON.stringify({eleccion:'no',hasta:Math.floor(Date.now()/86400000)+180}))""")
            page.reload()
            page.get_by_text('Paneles').click()
            page.evaluate("localStorage.setItem('ci-medicion', JSON.stringify({eleccion:'no',hasta:1}))")
            page.set_viewport_size({'width':390,'height':700})
            page.reload()
            with page.expect_response(lambda res:res.url==self.origin+API,timeout=5000) as second:
                page.get_by_text('Productos').click()
            self.assertEqual(second.value.status,204)
            self.assertEqual(second.value.request.post_data_json[1:3],[1,'m'])
            self.assertEqual(len(sent),2)
            self.seed()
            for w in [320,390,780,1420]:
                page.set_viewport_size({'width':w,'height':740})
                page.goto(self.origin+ADMIN)
                self.assertEqual(page.locator('.mapa-grid span').count(),32)
                self.assertTrue(page.locator('.mapa').evaluate('e=>e.scrollWidth<=e.clientWidth+1'))
            browser.close()

    def test_disenio_estable_al_rotar_mapa(self):
        # La autorización semanal del mapa cambia sin rediseñar la página.
        self.sql(SQL+"$db->exec('DROP TABLE IF EXISTS web_heat,web_metrics,web_measurement');")
        self.addCleanup(self.sql,SQL+"$db->exec('DROP TABLE IF EXISTS web_heat,web_metrics,web_measurement');")
        self.action=base.Analitica.action.__get__(self)
        base.Analitica.activate(self)
        def lectura():
            page=self.req('/')[1]
            ticket=re.search('data-ticket="([^"]+)"',page)[1]
            return re.search('data-mapa="([^"]+)"',page)[1],json.loads(base64.b64decode(ticket.split('.')[0]))[4]
        t1,d1=lectura()
        self.sql(SQL+'q("UPDATE mapa_control SET revision=revision+1");')
        t2,d2=lectura()
        self.assertNotEqual(t1,t2)
        self.assertEqual(d1,d2)

    def test_signed_input(self):
        token=self.ticket()
        self.assertEqual(token,self.ticket())
        payload=json.loads(base64.b64decode(token.split('.')[0]))
        self.assertEqual(payload[1:],[1,'/',['energia','productos']])
        good=[token,0,'m',7]
        self.assertEqual(self.send(good),204)
        self.assertEqual(self.send(good),204)
        for item in [[token+'x',0,'m',7],[token,-1,'m',7],[token,2,'m',7],[token,0,'m',32],
                     [token,0,'m',True],[token,0,'tablet',7],good+['otro'],{'texto':'ACPM'}]:
            self.assertEqual(self.send(item),400)
        for header in [{'Origin':'https://example.invalid'},{'Referer':self.origin+'/'},
                       {'Sec-Fetch-Site':'cross-site'},{'X-CI-Mapa':'0'}]:
            self.assertEqual(self.send(good,**header),403)
        for header in [{'DNT':'1'},{'Sec-GPC':'1'},{'Cookie':'prueba=1'},{'User-Agent':'Googlebot'}]:
            self.assertEqual(self.send(good,**header),404)
        self.assertEqual(self.query('SELECT cell_no,hits FROM mapa_semanal'),[dict(cell_no=7,hits=2)])
        self.assertEqual(self.query('SELECT * FROM access_rates'),[])
        self.assertEqual([r['Field'] for r in self.query('SHOW COLUMNS FROM mapa_semanal')],
            ['week_start','route','zone_key','viewport','cell_no','hits'])

    def test_exclusions(self):
        for path in ['/pqr/','/cuenta/','/pulso/','/cotizar/','/cobertura/','/admin/','/privacidad/',
                     '/legal/','/sin-catalogo/','/?contacto=1','/?preview=1','/?staff=1']:
            self.assertNotIn('data-mapa=',self.req(path)[1],path)
        for header in [{'DNT':'1'},{'Sec-GPC':'1'},{'Cookie':'prueba=1'},{'User-Agent':'Googlebot'}]:
            self.assertNotIn('data-mapa=',self.req('/',**header)[1])

    def test_pause_and_replay_limit(self):
        token=self.ticket()
        sample=[token,0,'m',6]
        action={'mapa_accion':'pausar','mapa_revision':'1','_csrf':'qa'}
        self.assertEqual(self.req(ADMIN,action,**{'X-Role':'editor'})[0],403)
        self.assertEqual(self.req(ADMIN,dict(action,_csrf='invalid'))[0],403)
        self.assertEqual(self.req(ADMIN,action)[0],200)
        self.sql(SQL+'mapa_instalar();')
        self.assertNotIn('data-mapa=',self.req('/')[1])
        self.assertEqual(self.send(sample),404)
        self.assertEqual(self.req(ADMIN,dict(action,mapa_accion='activar',mapa_revision='2'))[0],200)
        self.assertNotEqual(token,self.ticket())
        self.assertEqual(self.send(sample),204)
        self.assertEqual(self.query('SELECT * FROM mapa_semanal'),[])
        self.sql(SQL+"q('UPDATE mapa_control SET total=?,week_start=?',[MAPA_MAX,an_week(0)[0]]);")
        self.assertEqual(self.send([self.ticket(),1,'a',8]),204)
        self.assertEqual(self.query('SELECT * FROM mapa_semanal'),[])

    def seed(self):
        self.sql(SQL+"""
        foreach([[0,'actual',0,99],[1,'energia',1,20],[1,'energia',2,19],[1,'oculta',0,19],
                 [1,'energia',3,40],[13,'antigua',3,180]] as [$n,$z,$cell,$hits]) {
            q('INSERT INTO mapa_semanal VALUES(?,?,?,?,?,?)',[an_week($n)[0],'/',$z,'m',$cell,$hits]);
        }
        mapa_limpiar();
        """)

    def test_suppression_and_retention(self):
        self.seed()
        html=self.req(ADMIN)[1]
        self.assertIn('20 clics',html)
        self.assertIn('40 clics',html)
        for v in ('19 clics','oculta','actual ·','antigua'):
            self.assertNotIn(v,html)
        self.assertEqual(len(self.query('SELECT * FROM mapa_semanal')),5)
        data=json.loads(self.sql(SQL+"""
        $week=an_week(1);$partial=[$week[0],date('Y-m-d',strtotime($week[1].' -1 day'))];
        echo json_encode([mapa_resumen($week),mapa_resumen($partial),mapa_resumen(an_week(0))]);
        """))
        self.assertEqual(data[1:],[[],[]])
        self.assertEqual(int(data[0][0]['actions']),60)


if __name__=='__main__':
    unittest.main()
