"""Prueba aislada de la captura y lectura.

CI_QA_MYSQL_PORT=3307 python -B tests/test_analitica.py
Solo usa 127.0.0.1. CI_QA_CHROMIUM permite probar también la interfaz con
Playwright. El servidor de prueba y sus registros se eliminan al terminar.
"""
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from urllib import error, parse, request

ROOT = Path(__file__).resolve().parents[1]
PORT = os.environ.get("CI_QA_MYSQL_PORT")

CONNECTION = r"""
$schema=getenv('CI_QA_SCHEMA');
if (!preg_match('/^ci_test_[a-f0-9]{16}$/D',$schema)) exit(1);
$db=new PDO('mysql:host=127.0.0.1;port='.(int)getenv('CI_QA_MYSQL_PORT').';charset=utf8mb4',
    getenv('CI_QA_MYSQL_USER')?:'root',getenv('CI_QA_MYSQL_PASS')?:'',
    [PDO::ATTR_DEFAULT_FETCH_MODE=>PDO::FETCH_ASSOC,PDO::ATTR_EMULATE_PREPARES=>false,
     PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);
"""
CONFIG = r"""<?php
return [
 'app'=>'site','origin'=>getenv('CI_QA_ORIGIN'),'key'=>getenv('CI_QA_TOKEN'),
 'indexed'=>true,'pqr'=>'/pqr/',
 'dsn'=>'mysql:host=127.0.0.1;port='.(int)getenv('CI_QA_MYSQL_PORT').';dbname='.getenv('CI_QA_SCHEMA').';charset=utf8mb4',
 'dbuser'=>getenv('CI_QA_MYSQL_USER')?:'root'
];
"""
ROUTER = r"""<?php
if (PHP_SAPI!=='cli-server' || !hash_equals(getenv('CI_QA_TOKEN'),$_SERVER['HTTP_X_QA']??'')) {http_response_code(404);exit;}
$path=parse_url($_SERVER['REQUEST_URI'],PHP_URL_PATH);
if (preg_match('~^/assets/[a-z.-]+$~D',$path) && is_file(__DIR__.$path)) return false;
require 'app/layout.php';
require 'app/db.php';
require 'app/cms.php';
require 'app/analitica.php';
$user=null;
$local=true;
if ($path==='/api/analitica') analitica_api();
if ($path==='/api/analitica/informe') analitica_informe();
if ($path===AN_HOME) {
    $user=['role'=>$_SERVER['HTTP_X_ROLE']??'admin','id'=>1];
    $_SESSION=['csrf'=>'qa'];
    try {ob_start();analitica_admin();page('Analítica',ob_get_clean());}
    catch (DomainException $e) {http_response_code(422);exit;}
}
$source='<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"></head><body><main>'.
'<section data-track="energia" style="height:300px"><button>Paneles</button>'.
'<form><input value="no-leer"><button type="button">Privado</button></form></section>'.
'<section data-track="productos" style="height:500px">Productos</section>'.
'</main></body></html>';
if (isset($_GET['real'])) {
    $catalog=cms_catalog();
    $state=cms_get_public_state($catalog,'');
    $source=cms_html('/',file_get_contents(__DIR__.'/app/pages/index.html'),$catalog,$state,'');
}
if (isset($_GET['staff'])) $user=['role'=>'admin'];
echo analitica_inyectar($source,$path,$_GET['preview']??'');
"""
ADMIN = '/admin/analitica'
API = '/api/analitica'
READER = API + '/informe'


@unittest.skipUnless(PORT, 'Se requiere CI_QA_MYSQL_PORT para crear una base temporal.')
class Analitica(unittest.TestCase):
    @classmethod
    def sql(cls, code):
        return subprocess.run(['php','-r', CONNECTION+code], cwd=cls.folder, env=cls.env,
                              check=True, stdout=subprocess.PIPE, text=True).stdout

    @classmethod
    def query(cls, select):
        statement = '$db->exec("USE $schema"); $db->exec("SET time_zone=\'-05:00\'");'
        statement += 'echo json_encode($db->query(' + json.dumps(select) + ')->fetchAll());'
        return json.loads(cls.sql(statement))

    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.folder = folder = Path(work.name)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            host = '127.0.0.1:' + str(sock.getsockname()[1])
        cls.origin = 'http://' + host
        cls.token = secrets.token_hex(16)
        cls.env = dict(os.environ, CI_QA_SCHEMA='ci_test_' + secrets.token_hex(8),
                       CI_QA_ORIGIN=cls.origin, CI_QA_TOKEN=cls.token)
        (folder/'app').mkdir()
        for filename in ('db.php','layout.php','cms.php','cms.sql','common.sql','analitica.php','analitica.sql'):
            shutil.copy(ROOT/'production'/filename,folder/'app')
        cls.sql('$db->exec("CREATE DATABASE $schema CHARACTER SET utf8mb4");')
        cls.addClassCleanup(cls.sql, '$db->exec("DROP DATABASE $schema");')
        cls.sql('$db->exec("USE $schema");foreach (["common","cms"] as $f) $db->exec(file_get_contents("app/$f.sql"));')
        subprocess.run([sys.executable,'-B',str(ROOT/'build.py'),'--live','--out',str(folder/'app/pages')],check=True)
        (folder/'assets').mkdir()
        for filename in ('analitica.css','analitica.js','console.css'):
            shutil.copy(ROOT/'production'/filename,folder/'assets')
        for filename in ('regular.ttf','bold.ttf','marca.webp'):
            shutil.copy(ROOT/'dist/assets'/filename,folder/'assets')
        (folder/'config.php').write_text(CONFIG)
        (folder/'connection.txt').write_text(cls.env.get('CI_QA_MYSQL_PASS',''))
        (folder/'router.php').write_text(ROUTER)
        cls.stderr = open(folder/'test.log','w')
        cls.addClassCleanup(cls.stderr.close)
        server = subprocess.Popen(['php','-d','log_errors=1','-d','sendmail_path=/bin/false','-S',host,'router.php'],
                                  env=cls.env,cwd=folder,stdout=subprocess.DEVNULL,stderr=cls.stderr)
        cls.addClassCleanup(server.wait,5)
        cls.addClassCleanup(server.terminate)
        for _ in range(60):
            try:
                with socket.create_connection(('127.0.0.1',int(host.split(':')[1])),.3):
                    break
            except OSError:
                time.sleep(.1)

    def req(self,path,body=None,**extra):
        headers={'Origin':self.origin,'X-QA':self.token,**extra}
        data=None
        if body is not None:
            if path.startswith('/api/'):
                headers['Content-Type']='application/json'
                data=json.dumps(body).encode()
            else:
                data=parse.urlencode(body).encode()
        try:
            response=request.build_opener(request.ProxyHandler({})).open(
                request.Request(self.origin+path,data=data,headers=headers),timeout=8)
        except error.HTTPError as e:
            response=e
        with response:
            if response.status>=500:
                self.fail((self.folder/'test.log').read_text()[-1500:])
            return response.status,response.read().decode(errors='replace')

    def action(self,action,rev=0,**extra):
        return self.req(ADMIN,dict({'_csrf':'qa','accion':action,'revision':str(rev)},**extra))

    def ticket(self):
        return re.search('data-ticket="([^"]+)"',self.req('/')[1])[1]

    def setUp(self):
        # Únicamente el esquema aleatorio creado por la prueba.
        self.sql('$db->exec("USE $schema");$db->exec("DROP TABLE IF EXISTS web_heat,web_metrics,web_measurement");')

    def activate(self):
        self.assertEqual(self.action('instalar')[0],200)
        self.assertEqual(self.action('activar',0,aprobacion='si')[0],200)

    def test_1_disabled(self):
        self.assertNotIn('data-ticket',self.req('/')[1])
        self.assertEqual(self.req(API,{})[0],404)
        self.assertEqual(self.req(ADMIN,**{'X-Role':'editor'})[0],403)
        self.assertIn('Preparar tablas',self.req(ADMIN)[1])
        self.assertEqual(self.action('instalar',_csrf='incorrecto')[0],403)
        self.assertIn('Medición apagada',self.action('instalar')[1])
        self.assertNotIn('data-ticket',self.req('/')[1])
        self.assertEqual(self.action('activar')[0],422)
        self.assertIn('Medición encendida',self.action('activar',aprobacion='si')[1])
        self.assertEqual(self.action('pausar',0)[0],422)
        self.assertIn('Medición encendida',self.action('instalar')[1])

    def test_2_exclusions(self):
        self.activate()
        for url in ('/admin/','/cron/','/pqr/','/pqrs/','/pulso/','/privacidad/','/legal/','/cotizar/',
                    '/cobertura/','/cuenta/','/no-catalogada/','/?preview=all','/?staff'):
            self.assertNotIn('data-ticket',self.req(url)[1],url)
        for headers in ({'Sec-GPC':'1'},{'DNT':'1'},{'Cookie':'PHPSESSID=dummy'},{'User-Agent':'Googlebot'}):
            self.assertNotIn('data-ticket',self.req('/',**headers)[1])
        page=self.req('/?real')[1]
        self.assertIn('data-ticket',page)
        self.assertIn('data-track="familia-energia"',page)

    def test_3_schema(self):
        self.activate()
        good={'ticket':self.ticket(),'permiso':True,'ancho':'m','activo':42,'lectura':75,
              'zonas':{'energia':[1,1,2,1,1,1,7,[[1,3]]],'productos':[1,0,0,0,0,0,5,[]]}}
        for patch in ({'permiso':False},{'ticket':self.ticket()+'1'},{'ancho':'x'},{'campo':'x'},
                      {'lectura':101},{'activo':-1},{'zonas':{'correo':good['zonas']['energia']}},
                      {'zonas':{'energia':[0,1,2,1,0,1,0,[[5,3]]]}},
                      {'zonas':{'energia':[1,1,2,1,0,1,0,[[5,4]]]}}):
            self.assertEqual(self.req(API,good|patch)[0],400,patch)
        self.assertEqual(self.req(API,good,Origin='https://example.invalid')[0],403)
        self.assertEqual(self.req(API,good,Cookie='a=b')[0],404)
        self.assertEqual(self.req(API,good)[0],204)
        self.assertEqual(self.req(API,good)[0],204)
        self.assertEqual(self.query('SELECT hits FROM web_heat'),[{'hits':3}])
        self.assertEqual(self.query("SELECT views,s75,s90,active_seconds FROM web_metrics WHERE zone_key='_'"),
                         [{'views':1,'s75':1,'s90':0,'active_seconds':42}])
        self.assertEqual(self.query("SELECT keyboard_hits,repeat_groups,active_seconds FROM web_metrics WHERE zone_key='energia'"),
                         [{'keyboard_hits':1,'repeat_groups':1,'active_seconds':7}])

    def seed(self):
        self.activate()
        batch={'ticket':self.ticket(),'permiso':True,'ancho':'m','activo':42,'lectura':75,
               'zonas':{'energia':[1,1,2,1,1,1,7,[[1,3]]],'productos':[1,0,0,0,0,0,5,[]]}}
        self.assertEqual(self.req(API,batch)[0],204)
        self.assertEqual(self.req(READER)[0],404)
        date='DATE_SUB(CURRENT_DATE,INTERVAL (WEEKDAY(CURRENT_DATE)+1) DAY)'
        self.sql('$db->exec("USE $schema");$db->exec("SET time_zone=\'-05:00\'");'
                 f'$db->exec("UPDATE web_metrics SET day_co={date}");'
                 f'$db->exec("UPDATE web_heat SET day_co={date}");')
        self.assertEqual(json.loads(self.action('exportar',semana='1')[1])['cortes'],[])
        self.sql('$db->exec("USE $schema");$db->exec("UPDATE web_metrics SET views=20 WHERE zone_key!=\'productos\'");'
                 '$db->exec("UPDATE web_heat SET hits=20");')

    def test_4_report(self):
        self.seed()
        self.assertIn('Cuadrícula de 24',self.req(ADMIN)[1])
        self.assertNotIn('productos',self.req(ADMIN)[1])
        output=self.action('exportar',semana='1')[1]
        self.assertEqual(json.loads(output)['cortes'][0]['zonas'][0]['id'],'energia')
        self.assertNotIn('productos',output)
        self.assertEqual(self.action('exportar',semana='2 AND 1=1')[0],400)
        token=re.search(r'ci-report-[a-f0-9]{64}',self.action('emitir',1)[1])[0]
        self.assertNotIn(token,self.req(ADMIN)[1])
        self.assertEqual(self.req(READER)[0],403)
        self.assertEqual(self.req(READER+'?semana=1',Authorization='Bearer '+token)[0],404)
        self.assertEqual(self.req(READER,Authorization='Bearer '+token),(200,output))
        self.assertEqual(self.action('revocar',2)[0],200)
        self.assertEqual(self.req(READER,Authorization='Bearer '+token)[0],404)

    @unittest.skipUnless(os.getenv('CI_QA_CHROMIUM'),'Sin navegador local.')
    def test_5_browser(self):
        self.seed()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['CI_QA_CHROMIUM'],args=['--no-sandbox'])
            page=browser.new_page(extra_http_headers={'X-QA':self.token},user_agent='Mozilla/5.0 Chrome/130 Safari/537')
            summaries=[]
            page.on('request',lambda req:summaries.append(req.post_data_json) if req.url==self.origin+API else None)
            page.goto(self.origin+'/')
            page.evaluate('''() => localStorage.setItem('ci-medicion',JSON.stringify({aviso:'1',hasta:1,eleccion:'si'}))''')
            page.reload()
            self.assertTrue(page.get_by_text('Rechazar').is_visible())
            page.get_by_text('Rechazar').click()
            page.get_by_text('Paneles').click()
            page.reload()
            self.assertTrue(page.get_by_text('Preferencias de medición · Rechazada').is_visible())
            page.get_by_text('Preferencias de medición').click()
            page.get_by_text('Aceptar').click()
            page.get_by_text('Paneles').click()
            page.get_by_text('Preferencias de medición').click()
            page.get_by_text('Rechazar').click()
            page.reload()
            self.assertFalse(summaries)
            page.get_by_text('Preferencias de medición').click()
            page.get_by_text('Aceptar').click()
            page.evaluate("window.scrollTo(0,0)")
            page.wait_for_timeout(1200)
            page.get_by_text('Privado').click()
            page.get_by_text('Paneles').click()
            page.get_by_text('Paneles').press('Enter')
            with page.expect_response(lambda res:res.url==self.origin+API) as sent:
                page.evaluate("window.dispatchEvent(new PageTransitionEvent('pagehide'))")
            self.assertEqual(sent.value.status,204)
            self.assertEqual(len(summaries),1)
            self.assertNotIn('no-leer',json.dumps(summaries))
            self.assertEqual(summaries[0]['zonas']['energia'][:6],[1,1,1,0,1,0])
            for w in (375,1280):
                page.set_viewport_size({'width':w,'height':780})
                page.goto(self.origin+ADMIN)
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
                if os.getenv('CI_QA_SCREEN_DIR'):
                    page.screenshot(path=os.path.join(os.environ['CI_QA_SCREEN_DIR'],f'ana{w}.png'),full_page=True)
            browser.close()

    def test_6_pause(self):
        self.activate()
        old={'ticket':self.ticket(),'permiso':True,'ancho':'m','activo':42,'lectura':75,'zonas':{}}
        self.assertIn('Medición apagada',self.action('pausar',1)[1])
        self.assertEqual(self.req(API,old)[0],404)
        self.assertNotIn('data-ticket',self.req('/')[1])
        self.assertEqual(self.action('activar',2,aprobacion='si')[0],200)
        self.assertEqual(self.req(API,old)[0],400)
        self.sql('$db->exec("USE $schema");$db->exec("UPDATE web_measurement SET approved_notice=NULL");')
        self.assertNotIn('data-ticket',self.req('/')[1])
        self.assertEqual(self.req(API,old)[0],404)


if __name__=='__main__':
    unittest.main()
