"""Pruebas locales con PHP, MySQL/MariaDB de ensayo y datos sintéticos.

CI_QA_MYSQL_PORT=3307 python -B tests/test_cms_leads.py
Opcionales CI_QA_MYSQL_USER y CI_QA_MYSQL_PASS. Requiere permisos para
crear y retirar una base efímera aleatoria en 127.0.0.1. Sin correo saliente.
"""
import contextlib
from datetime import datetime, timedelta
import http.cookiejar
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
import uuid
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PORT = os.environ.get('CI_QA_MYSQL_PORT')

DB = r"""
if (PHP_SAPI!=='cli' && PHP_SAPI!=='cli-server') exit;
$name=getenv('TEST_DB');
if (!preg_match('/^ci_test_[a-f0-9]{16}$/D',$name)) exit(1);
$pdo=new PDO('mysql:host=127.0.0.1;port='.(int)getenv('CI_QA_MYSQL_PORT').';charset=utf8mb4',
    getenv('CI_QA_MYSQL_USER')?:'root',getenv('CI_QA_MYSQL_PASS')?:'',
    [PDO::ATTR_DEFAULT_FETCH_MODE=>PDO::FETCH_ASSOC,PDO::ATTR_EMULATE_PREPARES=>false,
     PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);
"""
APP = r"""<?php
require 'db.php';
if (PHP_SAPI!=='cli-server'||!hash_equals(getenv('QA_TOKEN'),$_SERVER['HTTP_X_QA']??'')) exit;
function h($s){return htmlspecialchars($s,ENT_QUOTES,'UTF-8');}
function audit($a,$b){}
function csrf(){return '<input type="hidden" name="_csrf" value="test">';}
function throttle($a,$b){}
function abort_http($a){http_response_code($a);exit;}
function redirect_to($a){header('Location: '.$a,true,303);exit;}
$user=['id'=>1,'role'=>$_SERVER['HTTP_X_ROLE']??'admin'];
session_start();
$path=parse_url($_SERVER['REQUEST_URI'],PHP_URL_PATH);
require_once 'cms.php';
require_once 'leads.php';
try {
    if ($path==='/api/solicitudes') leads_api();
    if ($path==='/admin/solicitudes') {leads_admin();exit;}
    if ($path==='/admin/contenido') {cms_admin();exit;}
    if (isset($_GET['offline'])) $db=null;
    cms_public($path);
} catch (DomainException $e) {http_response_code(409);}
"""
HELPERS = r"""
$pdo->exec("USE `$name`");
$db=$pdo;
$cfg=['origin'=>getenv('TEST_ORIGIN'),'notify'=>['test@example.invalid'],
      'pqr'=>'https://pqr.example.invalid/','indexed'=>true];
function q($s,$v=[]){global $db;$a=$db->prepare($s);$a->execute($v);return $a;}
"""
FORM = {'municipio':'Municipio','departamento':'Departamento','modalidad':'maquina',
        'sector':'avicola','notas':'=1+1','empresa':'Empresa de prueba','nombre':'Prueba',
        'email':'prueba@example.invalid','autorizacion':True}


@unittest.skipUnless(PORT, 'Configure CI_QA_MYSQL_PORT para habilitar la prueba aislada.')
class Site(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.work.cleanup)
        folder = Path(cls.work.name)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            host = '127.0.0.1:' + str(sock.getsockname()[1])
        cls.origin = 'http://' + host
        cls.token = secrets.token_hex(16)
        cls.env = dict(os.environ, TEST_DB='ci_test_' + secrets.token_hex(8),
                       TEST_ORIGIN=cls.origin, QA_TOKEN=cls.token)
        def run(code):
            return subprocess.run(['php', '-r', DB + code], cwd=folder, check=True, env=cls.env)
        run('$pdo->exec("CREATE DATABASE `$name` CHARACTER SET utf8mb4");')
        cls.addClassCleanup(run, '$pdo->exec("DROP DATABASE `$name`");')
        for name in ('cms','leads'):
            shutil.copy(ROOT/'production'/(name+'.php'),folder)
            shutil.copy(ROOT/'production'/(name+'.sql'),folder)
            run(HELPERS + f'$pdo->exec(file_get_contents("{name}.sql"));')
        shutil.copy(ROOT/'production/aviso.php',folder)
        shutil.copy(ROOT/'production/notificar.php',folder)
        subprocess.run([sys.executable,'-B',str(ROOT/'build.py'),'--live','--out',str(folder/'pages')],check=True)
        (folder/'router.php').write_text(APP)
        (folder/'db.php').write_text('<?php\n'+DB+HELPERS)
        cls.srv = subprocess.Popen(['php','-d','session.save_path='+str(folder),'-d','sendmail_path=/bin/false',
                                    '-S',host,'router.php'],env=cls.env,cwd=folder,
                                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        cls.addClassCleanup(cls.srv.wait,5)
        cls.addClassCleanup(cls.srv.terminate)
        for _ in range(30):
            try:
                with contextlib.closing(socket.create_connection(('127.0.0.1',int(host.split(':')[1])),.3)):
                    break
            except OSError:
                time.sleep(.1)

    def setUp(self):
        self.client=request.build_opener(request.ProxyHandler({}),request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.key=str(uuid.uuid4())
        self.role='admin'

    def req(self,path,body=None,notice=None):
        raw=None
        is_api=path.startswith('/api/')
        if body is not None:
            raw=(json.dumps(body) if is_api else parse.urlencode(body,doseq=True)).encode()
        headers={'Origin':self.origin,'Content-Type':'application/json' if is_api else 'application/x-www-form-urlencoded',
                 'Idempotency-Key':self.key,'X-QA':self.token,'X-Role':self.role}
        if notice is not None: headers['X-CI-Aviso']=notice
        try:
            response=self.client.open(request.Request(self.origin+path,data=raw,headers=headers),timeout=10)
        except error.HTTPError as e:
            response=e
        with response:
            return response.status,response.read().decode(errors='replace')

    def stamp(self):
        status,html=self.req('/admin/contenido')
        self.assertEqual(status,200)
        return re.search('name="stamp" value="([0-9-]+)"',html)[1]

    def change(self,action,**values):
        status,page=self.req('/admin/contenido',dict(stamp=self.stamp(),action=action,**values))
        self.assertEqual(status,200)
        return page

    def test_0_notice(self):
        api='/api/solicitudes'
        self.assertEqual(self.req(api,FORM,'sin-vigencia')[0],422)
        self.assertEqual(self.req(api,dict(FORM,autorizacion=False),'CI-2027-01-01')[0],400)
        code,first=self.req(api,FORM,'CI-2027-01-01')
        self.assertEqual(code,201)
        self.assertEqual(self.req(api,FORM),(200,first))
        self.assertEqual(self.req(api,dict(FORM,empresa='Cambio'))[0],409)
        detail=self.req('/admin/solicitudes?ref='+json.loads(first)['reference'])[1]
        self.assertIn('CI-2027-01-01',detail)
        self.assertIn('web/cotizar',detail)
        self.assertIn('Autorizo a Comercializadora Industrial Centro S.A.S.',detail)

    def test_1_leads(self):
        api='/api/solicitudes'
        status,obj=self.req(api,FORM)
        self.assertEqual(status,201,obj[:200])
        self.assertEqual(self.req(api,FORM),(200,obj))
        self.assertEqual(self.req(api,dict(FORM,nombre='Otro'))[0],409)
        self.assertEqual(self.req(api,dict(FORM,autorizacion=False))[0],400)
        detail='/admin/solicitudes?ref='+json.loads(obj)['reference']
        self.assertIn('Empresa de prueba', self.req(detail)[1])
        self.assertEqual(self.req(api,FORM,'CI-2027-01-01'),(200,obj))
        self.assertIn('Sin versión registrada',self.req(detail)[1])
        self.assertIn('Estado guardado', self.req(detail,dict(action='stage',stage='ganada',revision=1,responsable='Usuario de ensayo',proxima='2027-05-30'))[1])
        self.assertIn('Usuario de ensayo',self.req(detail)[1])
        listing='/admin/solicitudes?buscar='+json.loads(obj)['reference']
        self.assertIn('Usuario de ensayo',self.req(listing)[1])
        self.assertIn('2027-05-30',self.req(listing,dict(action='export'))[1])
        self.assertNotIn('Usuario de ensayo',self.req('/admin/solicitudes?buscar=CI-0000000000000000')[1])
        self.assertIn('Otro usuario', self.req(detail,dict(action='stage',stage='recibida',revision=1))[1])
        self.assertIn("'=1+1",self.req('/admin/solicitudes?estado=ganada',dict(action='export'))[1])
        self.role='editor'
        self.assertEqual(self.req(detail)[0],403)
        if Path('/bin/false').exists():
            retry=r'''
$ref=getenv('CURRENT_REF');
$q=$pdo->prepare("SELECT attempts,notified_at,next_notice FROM leads WHERE reference=?");
$q->execute([$ref]);$row=$q->fetch();
if ((int)$row['attempts']!==1 || $row['notified_at']!==null || !$row['next_notice']) exit(2);
$pdo->prepare("UPDATE leads SET next_notice=UTC_TIMESTAMP() WHERE reference=?")->execute([$ref]);
'''
            subprocess.run(['php','-r',DB+HELPERS+retry],cwd=self.work.name,check=True,
                env=dict(self.env,CURRENT_REF=json.loads(obj)['reference']))
            process=subprocess.run(['php','-d','sendmail_path=/bin/false','aviso.php'],cwd=self.work.name,
                                   env=self.env,capture_output=True,text=True)
            self.assertEqual(process.returncode,1)
            self.assertIn('reintento: 1',process.stdout)

    def test_1_requested_date(self):
        api='/api/solicitudes'
        today=datetime.now(ZoneInfo('America/Bogota')).date()
        previous=dict(FORM,fecha=(today-timedelta(days=1)).isoformat())
        status,reason=self.req(api,previous)
        self.assertEqual(status,422)
        self.assertEqual(json.loads(reason)['field'],'fecha')
        self.assertEqual(self.req(api,dict(FORM,fecha='2026-02-29'))[0],400)
        status,registered=self.req(api,dict(FORM,fecha=today.isoformat()))
        self.assertEqual(status,201)
        # Simular un registro confirmado ayer, antes de perder la respuesta.
        age_record=r"""
        $token=getenv('TEST_KEY');
        $row=q('SELECT payload FROM leads WHERE token=?',[$token])->fetchColumn();
        $data=json_decode($row,true,32,JSON_THROW_ON_ERROR);
        $data['fecha']=getenv('TEST_YESTERDAY');
        q('UPDATE leads SET payload=?, created_at=DATE_SUB(created_at,INTERVAL 1 DAY) WHERE token=?',
          [json_encode($data,JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR),$token]);
        """
        subprocess.run(['php','-r',DB+HELPERS+age_record],cwd=self.work.name,check=True,
                       env=dict(self.env,TEST_KEY=self.key,TEST_YESTERDAY=previous['fecha']))
        self.assertEqual(self.req(api,previous),(200,registered))
        self.assertEqual(self.req(api,dict(previous,nombre='Otra persona'))[0],409)
        self.key=str(uuid.uuid4())
        self.assertEqual(self.req(api,previous)[0],422)
        self.assertEqual(self.req(api,dict(FORM,fecha=(today+timedelta(days=1)).isoformat()))[0],201)

    def test_2_cms(self):
        self.assertIn('pqr.example.invalid',self.req('/')[1])
        self.assertNotIn('CI Pulso',self.req('/')[1])
        self.assertEqual(self.req('/pulso/')[0],404)
        self.assertEqual(self.req('/catalog.json')[0],404)
        self.assertEqual(self.req('/cotizar/?offline')[0],503)
        for route in ('/soluciones/', '/sectores/agro/', '/experiencia/', '/empresa', '/guias/'):
            self.assertEqual(self.req(route+'?offline')[0],503,route)
        self.assertEqual(self.req('/inexistente/?offline')[0],404)
        self.assertNotIn('/experiencia/',self.req('/?offline')[1])
        self.assertIn('CI Pulso',self.change('preview',mode='all'))
        self.assertEqual(self.req('/pulso/')[0],200)
        self.change('preview',mode='off')
        before=self.stamp()
        self.change('modules',**{'modules[]':['pulso','pqr']})
        self.assertEqual(self.req('/admin/contenido',dict(stamp=before,action='publish'))[0],409)
        self.assertNotIn('CI Pulso',self.req('/')[1])
        self.change('page',path='/',title='Nuevo <b>texto</b>',lead='C.I. Centro & Asociados')
        preview=self.change('preview',mode='draft')
        self.assertIn('CI Pulso',preview)
        self.assertNotIn('/experiencia/',preview)
        self.assertNotIn('/assets/marca-empresa-',preview)
        self.assertIn('Nuevo',preview)
        self.assertNotIn('<b>texto</b>',preview)
        self.assertEqual(self.req('/api/solicitudes',FORM)[0],403)
        self.assertEqual(self.req('/assets/caso-anterior.png')[0],404)
        self.assertEqual(self.req('/experiencia/empresa-anterior/')[0],404)
        self.role='editor'
        self.assertEqual(self.req('/admin/contenido',dict(action='publish',stamp=self.stamp()))[0],403)
        self.role='publicador'
        self.change('publish')
        self.assertIn('CI Pulso',self.req('/')[1])
        self.change('rollback',version=1)
        self.assertNotIn('CI Pulso',self.req('/')[1])
        self.role='admin'
        self.change('page',path='/cotizar/',title='Cotizar',lead='Indica el municipio.')
        self.change('publish')
        self.assertEqual(self.req('/cotizar/')[0],404)
        self.assertEqual(self.req('/cobertura/')[0],404)
        self.assertEqual(self.req('/api/solicitudes',FORM)[0],403)
        self.assertNotIn('href="/cotizar/',self.req('/experiencia/')[1])
        self.change('rollback',version=1)
        catalog=json.loads((Path(self.work.name)/'pages/catalog.json').read_text())
        for path in catalog['pages']:
            if path in ('/pulso/','/tienda/'):
                self.assertEqual(self.req(path)[0],404,path)
            else:
                status,html=self.req(path)
                self.assertEqual(status,200,path)
                self.assertIn('<h1>',html)
                self.assertNotIn('<b>Warning',html)

    def test_3_experiencias(self):
        route='/experiencia/'
        old=route+'mincivil'
        brand='/assets/marca-empresa-'
        folder=Path(self.work.name)/'pages'
        catalog=json.loads((folder/'catalog.json').read_text())
        self.assertEqual([k for k in catalog['pages'] if k.startswith(route)],[route])
        self.assertEqual(catalog['pages'][route]['module'],'casos')
        self.assertEqual(catalog['modules']['casos'],'Experiencias y marcas')
        self.assertIn(brand,self.req('/')[1])
        code,index=self.req('/llms.txt')
        self.assertEqual(code,200)
        self.assertIn('/#referencias',index)
        self.assertIn(catalog['marcas'][0],index)
        self.assertNotIn('/pulso/',index)
        self.assertNotIn('/admin/',index)
        self.assertNotIn(brand,self.req(route)[1])
        self.assertEqual(self.req(route+'inexistente/detalle/')[0],404)
        self.assertEqual(self.req(old+'?offline')[0],404)
        self.assertEqual(self.req(route+'inexistente/')[0],404)
        # Una copia antigua puede seguir en el árbol privado de un despliegue incremental.
        retired=folder/'assets/caso-anterior.png'
        retired.write_bytes(b'private')
        self.assertEqual(self.req('/assets/caso-anterior.png')[0],404)
        class StopRedirect(request.HTTPRedirectHandler):
            def redirect_request(self,*args):
                return None
        direct=request.build_opener(request.ProxyHandler({}),StopRedirect())
        for suffix in ('','/','/?sede=privada'):
            with self.assertRaises(error.HTTPError) as result:
                direct.open(request.Request(self.origin+old+suffix,headers={'X-QA':self.token}),timeout=10)
            with result.exception as response:
                self.assertEqual(response.code,308)
                self.assertEqual(response.headers['Location'],route)
                self.assertEqual(response.headers['Referrer-Policy'],'no-referrer')

        # Restauración de una versión antigua con nombres sintéticos, incluso en SEO.
        legacy=r"""
        $v=json_decode(q('SELECT snapshot FROM cms_versions WHERE id=1')->fetchColumn(),true);
        $v['pages']['/experiencia/empresa-anterior/']=['on'=>true];
        $v['pages']['/experiencia/']['fields']=['title'=>'Sede reconocible','lead'=>'Proyecto anterior'];
        $v['pages']['/']['fields']=['title'=>'Operación de EMPRESA ANTERIÓR','lead'=>'Texto editorial sin referencias'];
        q("INSERT INTO cms_versions(kind,created_at,summary,snapshot) VALUES('publicada',UTC_TIMESTAMP(),'Anterior',?)",[json_encode($v)]);
        echo $db->lastInsertId();
        """
        version=subprocess.run(['php','-r',DB+HELPERS+legacy],cwd=self.work.name,check=True,
                               env=self.env,capture_output=True,text=True).stdout.strip()
        self.addCleanup(self.change,'rollback',version=1)
        self.change('rollback',version=version)
        self.assertNotIn('Sede reconocible',self.req(route)[1])
        self.assertNotIn('Proyecto anterior',self.req('/admin/contenido?editar='+route)[1])
        self.assertNotIn(old,self.req('/sitemap.xml')[1])
        self.assertIn(route,self.req('/sitemap.xml')[1])
        home=self.req('/')[1]
        self.assertIn('Texto editorial sin referencias',home)
        self.assertNotIn('ANTERIÓR',home)
        self.assertIn(brand,home)
        fields=catalog['pages'][route]['fields']
        self.change('page',path=route,**fields)
        self.change('publish')
        self.assertNotIn(route,self.req('/')[1])
        self.assertNotIn(brand,self.req('/')[1])
        self.assertNotIn('ItemList',self.req('/')[1])
        self.assertNotIn('/#referencias',self.req('/llms.txt')[1])
        self.assertNotIn(route,self.req('/llms.txt')[1])
        self.assertNotIn(route,self.req('/sitemap.xml')[1])
        self.assertEqual(self.req(route)[0],404)
        self.assertEqual(self.req(old)[0],404)
        self.assertIn(brand,self.change('preview',mode='all'))
        self.assertEqual(self.req(route)[0],200)
        self.change('preview',mode='off')
        self.change('page',path=route,on='1',**dict(fields,title='Experiencias por necesidad'))
        self.change('publish')
        self.assertIn(brand,self.req('/')[1])
        if 'title' in fields:
            self.assertIn('Experiencias por necesidad',self.req(route)[1])

    def test_4_solar_publicacion_y_restauracion(self):
        catalog=json.loads((Path(self.work.name)/'pages/catalog.json').read_text())
        pages=catalog['pages']
        routes={entry['service']:path for path,entry in pages.items() if entry.get('service')}
        solar=routes['solar']
        previous=self.stamp().split('-')[1]

        def visible(enabled,preview=False):
            self.assertEqual(self.req(solar)[0],200 if enabled else 404)
            # Separar la cabecera del contenido para que un enlace del menú no
            # haga pasar las comprobaciones del catálogo o de la guía.
            def sections(path):
                status,html=self.req(path)
                self.assertEqual(status,200,path)
                self.assertEqual('data-preview="true"' in html,preview,path)
                header,separator,main=html.partition('<main')
                self.assertTrue(separator,path)
                return header,main.partition('</main>')[0]

            header,home=sections('/')
            _,listing=sections('/soluciones/')
            _,quote=sections('/cotizar/?linea=solar')
            _,sheet=sections('/compras/ficha-de-proveedor/?lineas=solar')
            _,guides=sections('/guias/')
            _,industry=sections('/sectores/industria/')
            # La otra línea debe seguir disponible aunque se oculte la solar.
            for slug,show in [('solar',enabled),('acpm',True)]:
                for source,markup in [('cabecera',header),('inicio',home),('catálogo',listing)]:
                    self.assertEqual(f'href="{routes[slug]}"' in markup,show,(slug,source))
                self.assertEqual(f'value="{slug}"' in quote,show,(slug,'cotizador'))
                self.assertEqual(f'value="{slug}"' in sheet,show,(slug,'filtro'))
                self.assertEqual(f'id="linea-{slug}"' in sheet,show,(slug,'ficha'))
                self.assertEqual(f'id="guia-{slug}"' in guides,show,(slug,'guía'))
            self.assertEqual('id="aplicacion-solar"' in industry,enabled)
            if not preview:
                for path in ['/sitemap.xml','/llms.txt']:
                    status,content=self.req(path)
                    self.assertEqual(status,200)
                    self.assertEqual(solar in content,enabled,path)
                    if path=='/sitemap.xml':
                        self.assertIn('<image:loc>',content)
                        self.assertEqual('/assets/linea-solar.webp' in content, enabled)
                    else:
                        self.assertEqual(pages[solar]['description'] in content, enabled)
            else:
                self.assertNotIn('<loc>',self.req('/sitemap.xml')[1])
                self.assertEqual(self.req('/llms.txt')[0],404)

        request_solar=dict(FORM,linea='solar',modalidad='solar')
        visible(True)
        try:
            self.change('page',path=solar,**pages[solar]['fields'])
            visible(True)
            self.change('preview',mode='draft')
            visible(False,preview=True)
            self.change('preview',mode='off')
            visible(True)
            self.change('publish')
            visible(False)
            self.assertEqual(self.req('/api/solicitudes',request_solar)[0],403)
            self.change('preview',mode='all')
            visible(True,preview=True)
        finally:
            self.change('rollback',version=previous)
        visible(True)
        self.assertEqual(self.req('/api/solicitudes',request_solar)[0],201)


    def test_4_switch_engineering(self):
        route='/soluciones/almacenamiento-y-mantenimiento/'
        pages=json.loads((Path(self.work.name)/'pages/catalog.json').read_text())['pages']
        old=self.stamp().split('-')[1]
        try:
            self.change('page',path=route,**pages[route]['fields'])
            self.change('publish')
            for path in ('/cotizar/','/cobertura/'):
                self.assertNotIn('value="ingenieria"',self.req(path)[1])
            self.assertEqual(self.req('/api/solicitudes',dict(FORM,linea='ingenieria',modalidad='ingenieria'))[0],403)
        finally:
            self.change('rollback',version=old)

    def test_5_migracion_versiones(self):
        # Simular una publicación anterior con un borrador pendiente y una sección
        # que ya estaba expresamente desactivada. Revertir la prueba completa.
        folder=Path(self.work.name)
        shutil.copy(ROOT/'production/migrations/003_portafolio.php',folder)
        code=r"""
        require 'db.php';require 'cms.php';require '003_portafolio.php';
        $catalog=cms_catalog();$db->beginTransaction();
        try {
            $v=cms_snapshot(1,$catalog);
            foreach ($catalog['pages'] as $path=>$item) {
                if (($item['id']??0)>=34) unset($v['pages'][$path]);
            }
            $v['pages']['/soluciones/urea/']=['on'=>false];
            foreach (['publicada','borrador'] as $kind) {
                if ($kind==='borrador') $v['pages']['/']['fields']['title']='Solo borrador';
                q("INSERT INTO cms_versions(kind,created_at,summary,snapshot) VALUES(?,UTC_TIMESTAMP(),'Anterior',?)",[$kind,json_encode($v)]);
                $ids[]=(int)$db->lastInsertId();
            }
            q('UPDATE cms_head SET draft=?,published=? WHERE id=1',[$ids[1],$ids[0]]);
            $head=cms_publish_portfolio($catalog);
            if ($head!==cms_publish_portfolio($catalog)) exit(1);
            foreach ($head as $label=>$id) {
                $s=cms_snapshot($id,$catalog,$label==='published');
                if (cms_line_published('urea',$catalog,$s) || !cms_line_published('solar',$catalog,$s)) exit(2);
                if (isset($s['pages']['/']['fields']['title'])!==($label==='draft')) exit(3);
                if ($s['modules']!==$v['modules']) exit(4);
            }
        } finally {$db->rollBack();}
        """
        subprocess.run(['php','-r',code],cwd=folder,env=self.env,check=True)

if __name__=='__main__':
    unittest.main()
