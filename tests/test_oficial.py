"""Valida el montaje corporativo sin consultar el DNS ni contactar servicios externos.

CI_QA_MYSQL_PORT=3307 python -B tests/test_oficial.py -v
La base opcional es efímera y sólo se admite MySQL en 127.0.0.1. El servidor
PHP local simula los encabezados del balanceador, sin probar certificados TLS.
"""
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import shutil
import sys
import tempfile
import time
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[1]
LIVE = 'cicentro.com.co'
WWW = 'www.' + LIVE
TEMP = 'portalci.rayogestion.com'
BASE = 'https://' + LIVE
ORIGINAL = 'https://' + TEMP
PORT = os.getenv('CI_QA_MYSQL_PORT')

# El cliente nunca sigue redirecciones. El "host" de prueba es sólo una cabecera.
ROUTER = r"""<?php
if (PHP_SAPI!=='cli-server' || !hash_equals(getenv('QA_TOKEN'), $_SERVER['HTTP_X_QA']??'')) exit;
$_SERVER['SERVER_NAME']=$_SERVER['HTTP_HOST'];
if (isset($_SERVER['HTTP_X_QA_HTTPS'])) $_SERVER['HTTPS']='on';
$dir=isset($_SERVER['HTTP_X_QA_TEMP'])?'cicentro-site':'cicentro-oficial';
require __DIR__.'/'.$dir.'/web/index.php';
"""
DB = r"""
$name=getenv('TEST_DB');
if (!preg_match('/^ci_test_[a-f0-9]{16}$/D',$name)) exit(1);
$pdo=new PDO('mysql:host=127.0.0.1;port='.(int)getenv('CI_QA_MYSQL_PORT'),
    getenv('CI_QA_MYSQL_USER')?:'root',getenv('CI_QA_MYSQL_PASS')?:'',
    [PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);
"""
CONFIG = r"""<?php
return [
    'origin'=>'https://portalci.rayogestion.com','app'=>'site','indexed'=>false,
    'user'=>'local','key'=>getenv('QA_TOKEN'),'notify'=>[],
    'dsn'=>'mysql:host=127.0.0.1;port='.(int)getenv('CI_QA_MYSQL_PORT').';dbname='.getenv('TEST_DB').';charset=utf8mb4',
    'dbuser'=>getenv('CI_QA_MYSQL_USER')?:'root','local_pqr'=>true,
    'pqr'=>'https://portalci.rayogestion.com/pqr','fallback_pqr'=>'https://pqr.rayogestion.com/'
];
"""


class Oficial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.root = folder = Path(work.name)
        cls.site = folder/'cicentro-oficial'
        cls.temp = folder/'cicentro-site'
        cls.env = dict(os.environ, QA_TOKEN=secrets.token_hex(16),
                       TEST_DB='ci_test_' + secrets.token_hex(8))
        subprocess.run([sys.executable, '-B', str(ROOT/'production/oficial.py'), str(folder)], check=True)
        cls.generated = {p.name for p in folder.iterdir()}
        subprocess.run([sys.executable, '-B', str(ROOT/'production/package.py'), str(folder),
                        '--site', ORIGINAL, '--portal', 'https://pulso.rayogestion.com'], check=True)
        (cls.temp/'config.php').write_text(CONFIG)
        (cls.temp/'connection.txt').write_text(cls.env.get('CI_QA_MYSQL_PASS', ''))
        pqr = folder/'cicentro-pqrs/web'
        pqr.mkdir(parents=True)
        (pqr/'index.html').write_text('<html><body>Formulario local</body></html>')
        (pqr/'enviar.php').write_text('<?php echo "Canal simulado";')
        if PORT:
            def sql(code):
                subprocess.run(['php', '-r', DB+code], cwd=folder, env=cls.env, check=True)
            cls.sql=staticmethod(sql)
            sql('$pdo->exec("CREATE DATABASE `$name` CHARACTER SET utf8mb4");')
            cls.addClassCleanup(sql, '$pdo->exec("DROP DATABASE `$name`");')
            sql('$pdo->exec("USE `$name`");$pdo->exec(file_get_contents("cicentro-site.sql"));')
        (folder/'router.php').write_text(ROUTER)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            cls.port = sock.getsockname()[1]
        srv = subprocess.Popen(['php', '-d', 'sendmail_path=/bin/false', '-d', 'allow_url_fopen=0',
                                '-S', '127.0.0.1:'+str(cls.port), 'router.php'],
                               cwd=folder, env=cls.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.addClassCleanup(srv.wait, 5)
        cls.addClassCleanup(srv.terminate)
        for _ in range(50):
            try:
                with socket.create_connection(('127.0.0.1', cls.port), .3):
                    break
            except OSError:
                time.sleep(.05)
        else:
            raise RuntimeError('No inició el servidor local de pruebas')

    def req(self, path='/', host=LIVE, *, method='GET', tls='on', origin=None, temp=False,
            cookie=None, body=None, key=None, extra_headers=None):
        headers = {'Host':host,'X-QA':self.env['QA_TOKEN']}
        headers.update(extra_headers or {})
        if tls=='on':
            headers['X-QA-Https']='1'
        elif tls=='proxy':
            headers['X-Forwarded-Proto']='https'
        if origin:
            headers['Origin']=origin
        if temp:
            headers['X-QA-Temp']='1'
        if cookie:
            headers['Cookie']=cookie
        if body:
            headers.update({'Content-Type':'application/json','Idempotency-Key':key})
        client = HTTPConnection('127.0.0.1', self.port, timeout=6)
        try:
            client.request(method, path, body, headers)
            response = client.getresponse()
            return response.status, response.headers, response.read().decode()
        finally:
            client.close()

    def test_verificacion_google_solo_archivo_instalado(self):
        name = 'google' + secrets.token_hex(8) + '.html'
        path = '/' + name
        proof = self.site / 'web' / name
        body = 'google-site-verification: ' + name
        self.assertEqual(self.req(path)[0], 404)
        try:
            proof.write_text(body)
            code, headers, text = self.req(path)
            self.assertEqual((code, text), (200, body))
            self.assertNotIn('Set-Cookie', headers)
            self.assertEqual(self.req(path, method='HEAD')[::2], (200, ''))
            self.assertEqual(self.req(path, method='POST')[0], 405)
            self.assertEqual(self.req(path, WWW)[1]['Location'], BASE + path)
            self.assertEqual(self.req(path, TEMP)[0], 404)
            proof.write_text(body + ' extra')
            self.assertEqual(self.req(path)[0], 404)
            proof.unlink()
            proof.symlink_to(self.site / 'web' / 'index.php')
            self.assertEqual(self.req(path)[0], 404)
        finally:
            proof.unlink(missing_ok=True)
        self.assertEqual(self.req(path)[0], 404)

    def test_packaging(self):
        self.assertEqual(self.generated, {'cicentro-oficial'})
        self.assertEqual({x.name for x in self.site.iterdir()}-{'sessions'}, {'app','web'})
        self.assertTrue((self.site/'web/.htaccess').is_file())
        for p in self.site.rglob('*'):
            self.assertNotIn(p.name, {'connection.txt','config.php','activation.txt','aviso.php','indexable'})
            if p.suffix=='.sql':
                self.assertEqual(p.parent,self.site/'app')
                self.assertIn(p.name,{'seguimiento_comercial.sql','noticias.sql','analitica.sql','lead_attribution.sql'})
                self.assertNotRegex(p.read_text(),r'(?i)\b(DROP|TRUNCATE|DELETE\s+FROM)\s')
        self.assertEqual(list((self.site/'web').rglob('*.php')), [self.site/'web/index.php'])
        for location, expected in [(self.site,BASE),(self.temp,ORIGINAL)]:
            catalog=json.loads((location/'app/pages/catalog.json').read_text())
            self.assertEqual(catalog['origin'],expected)

    @unittest.skipUnless(PORT,'Se requiere CI_QA_MYSQL_PORT')
    def test_independent_site(self):
        for name in ('config.php','connection.txt'):
            shutil.copy2(self.temp/name,self.site/name)
        source=self.temp/'app/db.php'
        source.rename(source.with_suffix('.disabled'))
        try:
            self.assertEqual(self.req('/soluciones/')[0],200)
            self.assertIn('noindex', self.req('/')[1]['X-Robots-Tag'])
            for path,redirect in [('/og-image.jpg','/assets/portada.webp'),('/sitemap-index.xml','/sitemap.xml'),('/sitemap-0.xml','/sitemap.xml')]:
                code,head,_=self.req(path)
                self.assertIn(code,(301,302))
                self.assertEqual(head['Location'],BASE+redirect)
        finally:
            source.with_suffix('.disabled').rename(source)
            for name in ('config.php','connection.txt'):
                (self.site/name).unlink()

    def test_alias_and_scheme(self):
        path='/cotizar/?sector=energia&dato=a%20b%23c'
        for host,tls in [(WWW,'on'),(WWW,'off'),(LIVE,'off'),(WWW.upper(),'proxy')]:
            with self.subTest(host=host,tls=tls):
                for method in ('GET','HEAD'):
                    status,headers,_=self.req(path,host,tls=tls,method=method)
                    self.assertEqual(status,308)
                    self.assertEqual(headers['Location'],BASE+path)
                self.assertEqual(self.req(path,host,tls=tls,method='POST')[0],403)
        for host in [TEMP,'dominio.invalid',LIVE+'.invalid']:
            self.assertEqual(self.req(host=host)[0],404)
        self.assertEqual(self.req('/a/../b',WWW)[0],400)

    @unittest.skipUnless(PORT,'Se requiere CI_QA_MYSQL_PORT')
    def test_host_and_indexing(self):
        for temp,host,origin in [(True,TEMP,ORIGINAL),(False,LIVE,BASE)]:
            for tls in ('on','proxy'):
                code,headers,page=self.req(host=host,temp=temp,tls=tls)
                self.assertEqual(code,200)
                self.assertIn('noindex',headers['X-Robots-Tag'])
                self.assertIn(f'rel="canonical" href="{origin}/"',page)
                self.assertIn(f'href="{origin}/pqr"',page)
                self.assertIn('Disallow: /',self.req('/robots.txt',host,temp=temp)[2])
            self.assertEqual(self.req('/pulso/',host,temp=temp)[0],404)
        # Sólo en la BD efímera: un cambio editorial debe verse en ambos orígenes.
        self.sql(r'''
        $pdo->exec("USE `$name`");
        $view=json_decode($pdo->query("SELECT snapshot FROM cms_versions WHERE id=1")->fetchColumn(),true);
        $view['modules']['pulso']=true;
        $pdo->prepare("UPDATE cms_versions SET snapshot=? WHERE id=1")->execute([json_encode($view)]);
        ''')
        for temp,host in [(True,TEMP),(False,LIVE)]:
            self.assertIn('https://pulso.rayogestion.com/ingresar',self.req('/pulso/',host,temp=temp)[2])
        self.assertEqual(self.req(host=LIVE,temp=True)[0],404)
        flag=self.site/'app/indexable'
        flag.write_text('1')
        self.addCleanup(flag.unlink)
        self.assertIn(BASE+'/sitemap.xml',self.req('/robots.txt')[2])
        self.assertIn('Disallow: /',self.req('/robots.txt',TEMP,temp=True)[2])
        self.assertNotIn(ORIGINAL,self.req('/sitemap.xml')[2])

    @unittest.skipUnless(PORT,'Se requiere CI_QA_MYSQL_PORT')
    def test_form_origin_and_shared_database(self):
        api='/api/solicitudes'
        submit='/pqr/enviar.php'
        data=json.dumps({'municipio':'Municipio','departamento':'Departamento','modalidad':'maquina',
                         'sector':'avicola','empresa':'Prueba','nombre':'Prueba','autorizacion':True,
                         'email':'prueba@example.invalid'})
        key=str(uuid.uuid4())
        for origin in (ORIGINAL, 'https://'+WWW, None):
            for path in (api,submit):
                self.assertEqual(self.req(path,method='POST',origin=origin)[0],403)
        self.assertIn('Formulario local',self.req('/pqr')[2])
        self.assertEqual(self.req(submit,method='POST',origin=BASE)[2],'Canal simulado')
        code,_,result=self.req(api,method='POST',origin=BASE,body=data,key=key)
        self.assertEqual(code,201)
        code,_,repeat=self.req(api,TEMP,temp=True,method='POST',origin=ORIGINAL,body=data,key=key)
        self.assertEqual((code,repeat),(200,result))

    @unittest.skipUnless(PORT,'Se requiere CI_QA_MYSQL_PORT')
    def test_canal_declarado_voluntario(self):
        data=json.dumps(dict(porConfirmar=True, modalidad='maquina', sector='otro',
                             empresa='Ensayo', nombre='Prueba', autorizacion=True,
                             email='prueba@example.invalid'))
        def send(source=None,page=None,key=None,host=LIVE,notice=True,**headers):
            if notice: headers['X-CI-Aviso']='CI-2027-01-01'
            if source: headers['X-CI-Canal']='CI-CANAL-2027-01-01 '+source
            if page: headers['X-CI-Pagina']=page
            status,_,result=self.req('/api/solicitudes',host,method='POST',body=data,
                    key=key or str(uuid.uuid4()),temp=host==TEMP,origin='https://'+host,extra_headers=headers)
            self.assertIn(status,[200,201],result)
            return json.loads(result)['reference']
        def lookup(ref):
            stmt="""$pdo->exec("USE `$name`");
            $q=$pdo->prepare("SELECT source,landing,notice_version FROM lead_attribution WHERE reference=?");
            $q->execute([getenv('CI_REF')]);echo json_encode($q->fetchAll(PDO::FETCH_NUM));"""
            return json.loads(subprocess.check_output(['php','-r',DB+stmt],env=dict(self.env,CI_REF=ref)))
        key=str(uuid.uuid4())
        ref=send('google','/soluciones/paneles-solares/',key)
        self.assertEqual(ref,send('otro','/',key))
        self.assertEqual(lookup(ref),[['google','/soluciones/paneles-solares/','CI-CANAL-2027-01-01']])
        for path in [None,'/pqr/','/pulso/','/admin/','/guias/inexistente/',
                     '/noticias/borrador/','/soluciones/?q=texto','https://example.invalid/']:
            self.assertEqual(lookup(send('ia',path)),[['ia',None,'CI-CANAL-2027-01-01']])
        for ref in [send(None,'/'),send('falso'),send('otro',notice=False),
                    send('google',host=TEMP),send('google',DNT='1'),
                    send('google',**{'Sec-GPC':'1'}),send(**{'X-CI-Canal':'antiguo google'})]:
            self.assertEqual(lookup(ref),[])
        # El canal ya registrado no se añade después a un envío sin consentimiento.
        key=str(uuid.uuid4())
        untracked=send(key=key)
        self.assertEqual(untracked,send('comercial','/',key))
        self.assertEqual(lookup(untracked),[])
        # Durante la actualización, recibir y confirmar cotizaciones tiene prioridad.
        migration=(ROOT/'production/migrations/lead_attribution.sql').read_text().strip()
        self.assertIn(migration,(ROOT/'production/leads.sql').read_text())
        self.sql('$pdo->exec("USE `$name`");$pdo->exec("RENAME TABLE lead_attribution TO ci_old_attribution");')
        try:
            untracked=send('comercial','/')
        finally:
            self.sql('$pdo->exec("USE `$name`");$pdo->exec("RENAME TABLE ci_old_attribution TO lead_attribution");')
        self.assertEqual(lookup(untracked),[])

    @unittest.skipUnless(PORT,'Se requiere CI_QA_MYSQL_PORT')
    def test_session_isolation(self):
        code,headers,html=self.req('/ingresar')
        self.assertEqual(code,200)
        cookie=headers['Set-Cookie']
        self.assertTrue(cookie.startswith('__Host-ciCentro='))
        for attr in ['secure','httponly','samesite=lax']:
            self.assertIn(attr,cookie.lower())
        self.assertNotIn('domain=',cookie.lower())
        key=cookie.split(';',1)[0]
        def csrf(page):
            return re.search('name="_csrf" value="([^"]+)"',page)[1]
        token=csrf(html)
        self.assertEqual(csrf(self.req('/ingresar',cookie=key)[2]),token)
        self.assertNotEqual(csrf(self.req('/ingresar',TEMP,temp=True,cookie=key)[2]),token)
        self.assertNotEqual((self.site/'sessions').resolve(),(self.temp/'sessions').resolve())


if __name__=='__main__':
    unittest.main()
