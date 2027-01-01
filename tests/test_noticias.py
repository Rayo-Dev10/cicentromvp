"""Pruebas de noticias con el CMS real, MariaDB local y Chromium opcional.

CI_QA_MYSQL_PORT=3307 CI_QA_CHROMIUM=/ruta/chromium python -B tests/test_noticias.py -v
La base aleatoria, el servidor ligado a 127.0.0.1 y los archivos son efímeros.
La sesión se simula en el enrutador privado. No se envía correo ni se accede a
fuentes externas. El navegador interactúa solo con esta instalación local.
"""
from http.client import HTTPConnection
from pathlib import Path
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.parse import urlencode, urlsplit
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cms_leads import ROOT, PORT, DB, HELPERS

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PANEL = '/admin/noticias'
NEWS = '/noticias/'
PRICE = 'precios-gasolina-acpm-enero-2027'
OTHER = 'precio-o-consumo-de-combustible'
ORIGIN = 'https://noticias.invalid'
APP = r"""<?php
if (PHP_SAPI!=='cli-server' || !hash_equals(getenv('QA_TOKEN'),$_SERVER['HTTP_X_QA']??'')) {
    http_response_code(403);exit;
}
$path=parse_url($_SERVER['REQUEST_URI'],PHP_URL_PATH);
if (preg_match('~^/assets/[a-zA-Z0-9_.-]+$~D',$path)) return false;
require 'db.php';
require 'layout.php';
require 'auth.php';
require 'cms.php';
require 'noticias.php';
date_default_timezone_set('America/Bogota');
$cfg['app']='site';
$_SESSION=['csrf'=>'local'];
function audit($action,$subject) {}
$user=null;
try {
    if ($path===NEWS_BASE) {
        $user=['id'=>1,'role'=>$_SERVER['HTTP_X_ROLE']??''];
        if ($_SERVER['REQUEST_METHOD']==='POST' && field('_csrf')!==$_SESSION['csrf']) abort_http(403);
        ob_start();
        noticias_admin();
        page('Noticias',ob_get_clean());
    }
    cms_public($path);
} catch (DomainException $e) {
    if ($db->inTransaction()) $db->rollBack();
    if (ob_get_level()) ob_clean();
    http_response_code(409);
    echo h($e->getMessage());
}
"""


@unittest.skipUnless(PORT, 'Requiere MariaDB/MySQL local en CI_QA_MYSQL_PORT')
class Noticias(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        root = Path(work.name)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            cls.port = sock.getsockname()[1]
        cls.local = 'http://127.0.0.1:' + str(cls.port)
        cls.token = secrets.token_hex(16)
        env = dict(os.environ, TEST_DB='ci_test_'+secrets.token_hex(8),
                   QA_TOKEN=cls.token, TEST_ORIGIN=ORIGIN)

        def sql(code):
            return subprocess.check_output(['php','-r',DB+code],cwd=root,env=env,text=True)

        cls.sql = staticmethod(sql)
        sql('$pdo->exec("CREATE DATABASE `$name` CHARACTER SET utf8mb4");')
        cls.addClassCleanup(sql, '$pdo->exec("DROP DATABASE `$name`");')
        for name in ('cms.php','cms.sql','noticias.php','noticias.sql','edicion.php','auth.php','layout.php'):
            shutil.copy2(ROOT/'production'/name, root/name)
        sql(HELPERS+'$pdo->exec(file_get_contents("cms.sql"));')
        (root/'router.php').write_text(APP)
        (root/'db.php').write_text('<?php\n'+DB+HELPERS)
        subprocess.run([sys.executable,'-B',str(ROOT/'build.py'),'--live','--out',str(root/'pages'),
                        '--host',ORIGIN],check=True,stdout=subprocess.DEVNULL)
        shutil.move(root/'pages/assets',root/'assets')
        for name in ('noticias.js','noticias.css','console.css'):
            if (ROOT/'production'/name).is_file():
                shutil.copy2(ROOT/'production'/name,root/'assets'/name)
        srv = subprocess.Popen(['php','-d','sendmail_path=/bin/false','-d','allow_url_fopen=0',
                                '-S',f'127.0.0.1:{cls.port}','router.php'],env=env,cwd=root,
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        cls.addClassCleanup(srv.wait,5)
        cls.addClassCleanup(srv.terminate)
        for _ in range(40):
            try:
                with socket.create_connection(('127.0.0.1',cls.port),.2):
                    return
            except OSError:
                time.sleep(.1)
        raise RuntimeError('No se pudo abrir el servidor de prueba')

    def setUp(self):
        self.sql(HELPERS+"""$pdo->exec("DROP TABLE IF EXISTS news_home,news_revisions,news_items,news_inbox,news_settings");""")

    def req(self, path, role='admin', data=None, expected=200):
        conn=HTTPConnection('127.0.0.1',self.port,timeout=10)
        try:
            conn.request('GET' if data is None else 'POST',path,
                         None if data is None else urlencode(data),
                         {'X-QA':self.token,'X-Role':role,'Content-Type':'application/x-www-form-urlencoded'})
            resp=conn.getresponse()
            text=resp.read().decode()
            self.assertEqual(resp.status,expected,(path,role,text[:300]))
            self.assertNotRegex(text,r'(Fatal error|Warning|Deprecated):')
            if expected in (303,308):
                return resp.getheader('Location')
            return text
        finally:
            conn.close()

    def form(self, action, slug='', role='admin', version=None):
        if action=='save':
            path=PANEL+'?edit='+slug
        elif action in ('publish','restore'):
            path=PANEL+'?preview='+slug+('&v='+str(version) if version else '')
        else:
            path=PANEL
        html=self.req(path,role)
        for part in re.findall('<form[^>]*>(.*?)</form>',html,re.S):
            values=dict(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"',part))
            if values.get('action')==action and values.get('slug','')==slug:
                return values
        self.fail('No aparece la operación '+action+' para '+slug)

    def change(self, action, slug='', role='admin', version=None, expected=303, **values):
        data=self.form(action,slug,role,version)
        return self.req(PANEL,role,dict(data,**values),expected)

    def visible(self, *slugs):
        home=self.req('/')
        page=self.req(NEWS,expected=200 if slugs else 404)
        xml=ET.fromstring(self.req('/sitemap.xml'))
        ns={'s':'http://www.sitemaps.org/schemas/sitemap/0.9'}
        indexed={node.findtext('s:loc',namespaces=ns):node.findtext('s:lastmod',namespaces=ns)
                 for node in xml.findall('s:url',ns)}
        llms=self.req('/llms.txt')
        self.assertEqual('href="/noticias/"' in home, bool(slugs))
        self.assertEqual(ORIGIN+NEWS in indexed,bool(slugs))
        self.assertEqual(ORIGIN+NEWS+')' in llms,bool(slugs))
        for slug in (PRICE,OTHER):
            path=NEWS+slug+'/'
            included=slug in slugs
            item=self.req(path,expected=200 if included else 404)
            self.assertEqual(ORIGIN+path in indexed,included)
            self.assertEqual(ORIGIN+path in llms,included)
            self.assertEqual('href="'+path+'"' in page,included)
            if included:
                self.assertRegex(indexed[ORIGIN+path],r'^\d{4}-\d\d-\d\dT')
                self.assertIn('rel="canonical" href="'+ORIGIN+path+'"',item)
                self.assertIn('<footer',item)
                graph=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',item,re.S)[1])
                self.assertEqual(graph['@type'],'NewsArticle')
                self.assertEqual(graph['url'],ORIGIN+path)
                self.assertNotIn('article:published_time',page)
                self.assertIn('content="'+graph['datePublished']+'"',item)
                self.assertIn('content="'+graph['dateModified']+'"',item)
                for document in (page,item):
                    for field in ['og:site_name','og:image:width','og:image:height','og:image:type',
                                  'og:image:alt','twitter:title','twitter:description','twitter:image','twitter:image:alt']:
                        self.assertEqual(document.count('"'+field+'"'),1,field)
                    self.assertIn('name="twitter:image" content="'+graph['image']+'"',document)

    def test_rss_solo_versiones_publicas(self):
        from email.utils import parsedate_to_datetime
        feed=NEWS+'rss.xml'
        self.req(feed,'',expected=404)
        self.change('prepare')
        self.change('save',OTHER,title='Gasolina & ACPM <Colombia>',summary='A & B <em>texto</em>',
                    body='Cuerpo fuera del RSS',sources='https://fuente.invalid/informe')
        self.change('publish',OTHER,checked='yes')
        self.req(feed,'',expected=404)
        self.change('open')
        body=self.req(feed,'')
        root=ET.fromstring(body)
        self.assertEqual((root.tag,root.get('version')),('rss','2.0'))
        channel=root.find('channel')
        self.assertEqual(channel.findtext('link'),ORIGIN+NEWS)
        atom=channel.find('{http://www.w3.org/2005/Atom}link')
        self.assertEqual((atom.get('rel'),atom.get('href')),('self',ORIGIN+feed))
        item,=channel.findall('item')
        self.assertEqual(item.findtext('link'),ORIGIN+NEWS+OTHER+'/')
        self.assertEqual(item.findtext('guid'),item.findtext('link'))
        self.assertEqual(item.findtext('title'),'Gasolina & ACPM <Colombia>')
        self.assertEqual(item.findtext('description'),'A &amp; B &lt;em&gt;texto&lt;/em&gt;')
        self.assertIsNotNone(parsedate_to_datetime(item.findtext('pubDate')).tzinfo)
        self.assertNotIn('Cuerpo fuera del RSS',body)
        self.assertNotIn(PRICE,body)
        self.change('save',OTHER,title='Versión privada',summary='Resumen reservado',
                    body='Borrador',sources='')
        self.assertEqual(self.req(feed,''),body)
        self.change('publish',PRICE,checked='yes')
        self.change('home',**{'destacadas[]':OTHER})
        self.assertEqual(len(ET.fromstring(self.req(feed,'')).findall('channel/item')),2)
        self.change('off',PRICE)
        self.assertEqual(self.req(feed,''),body)
        self.change('close')
        self.req(feed,'',expected=404)
        self.change('open')
        self.change('off',OTHER)
        self.req(feed,'',expected=404)
        self.sql(HELPERS+"""
        for ($n=1;$n<=32;$n++) {
            $pdo->exec("INSERT INTO news_items (slug,live,enabled,published,updated)
                VALUES ('art-$n',1,1,1600000000+$n,1600001000-$n)");
            $pdo->exec("INSERT INTO news_revisions (slug,version,title,summary,body,sources,author)
                VALUES ('art-$n',1,'Titular $n','Resumen','Detalle','',1)");
        }""")
        items=ET.fromstring(self.req(feed,'')).findall('channel/item')
        self.assertEqual([i.findtext('title') for i in items],
                         [f'Titular {n}' for n in range(32,2,-1)])


    @unittest.skipUnless(sync_playwright and os.getenv('CI_QA_CHROMIUM'), 'Requiere Chromium local')
    def test_varias_destacadas_sin_apagar_otras(self):
        self.change('prepare')
        self.change('publish',PRICE,checked='yes')
        self.change('publish',OTHER,checked='yes',original='yes')
        self.change('open')
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv('CI_QA_CHROMIUM'))
            try:
                page=browser.new_page(viewport={'width':320,'height':800},locale='es-CO',
                                      extra_http_headers={'X-QA':self.token,'X-Role':'admin'},
                                      reduced_motion='reduce',service_workers='block')
                page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(self.local+'/') else r.abort())
                page.set_default_timeout(6000)
                page.goto(self.local+PANEL)
                boxes=page.locator('.n-picks input[type=checkbox]')
                self.assertEqual(boxes.count(),2)
                boxes.first.check()
                boxes.last.check()
                save=page.get_by_role('button',name='Guardar destacadas')
                save.click()
                self.assertEqual(page.locator('.n-picks input:checked').count(),2)
                page.wait_for_load_state('load')
                page.evaluate('document.fonts.ready.then(()=>true)')
                self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'))
                page.get_by_role('link',name='Ver en el inicio').click()
                for w in [320,390,768,801,1440]:
                    page.set_viewport_size({'width':w,'height':830})
                    self.assertEqual(page.locator('#noticias-inicio article').count(),2)
                    self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'))
                page.goto(self.local+PANEL)
                boxes.last.uncheck()
                save.click()
                self.assertEqual(page.locator('.n-picks input:checked').count(),1)
                self.visible(PRICE,OTHER)
                self.assertIn('Noticia destacada',self.req('/'))
                page.get_by_role('button',name='Volver a la más reciente').click()
                self.assertIn('Última noticia',self.req('/'))
                self.assertEqual(page.locator('.n-picks input:checked').count(),0)
                self.visible(PRICE,OTHER)
            finally:
                browser.close()

    def test_inicio_seleccion_y_migracion(self):
        self.change('prepare')
        self.sql(HELPERS+'$pdo->exec("DROP TABLE news_home");')
        self.change('publish',PRICE,checked='yes')
        self.change('open')
        def destacados(*slugs):
            home=self.req('/')
            self.assertEqual('id="noticias-inicio"' in home, bool(slugs))
            for slug in (PRICE,OTHER):
                self.assertEqual('href="'+NEWS+slug+'/"' in home,slug in slugs)
            return home
        self.assertIn('Última noticia',destacados(PRICE))
        form=self.form('home')
        self.req(PANEL,'editor',dict(form,**{'destacadas[]':PRICE}),403)
        self.req(PANEL,'admin',dict(form,**{'destacadas[]':OTHER}),409)
        self.req(PANEL,'admin',dict(form,completa='0',**{'destacadas[]':PRICE}),409)
        self.req(PANEL,'publicador',dict(form,**{'destacadas[]':PRICE}),303)
        self.change('publish',OTHER,checked='yes',original='yes')
        self.req(PANEL,'admin',dict(form,**{'destacadas[]':OTHER}),409)
        self.assertIn('Noticia destacada',destacados(PRICE))
        self.visible(PRICE,OTHER)
        self.assertNotIn('name="destacadas[]"',self.req(PANEL,'editor'))
        self.change('save',PRICE,role='editor',title='Texto en revisión',body='Cuerpo privado',
                    summary='Resumen privado',sources='https://fuente.invalid/')
        self.assertNotIn('Texto en revisión',destacados(PRICE))
        self.change('close')
        destacados()
        self.change('open')
        destacados(PRICE)
        self.change('off',PRICE)
        self.assertIn('Última noticia',destacados(OTHER))
        self.change('resume',PRICE,version=1)
        self.sql(HELPERS+f"""$pdo->exec("UPDATE news_items SET published=published-120 WHERE slug='{PRICE}'");""")
        destacados(OTHER)
        self.change('home',**{'destacadas[]':PRICE})
        destacados(PRICE)
        self.change('automatic')
        destacados(OTHER)

    def test_interruptores_y_mapa(self):
        self.visible()
        prepare=self.form('prepare')
        for _ in range(2):
            self.req(PANEL,data=prepare,expected=303)
        self.assertIn('0 de 2',self.req(PANEL))
        # Aunque no se ofrezca el botón sin noticias, el servidor debe rechazar
        # una solicitud de apertura válida con la selección vacía.
        publish=self.form('publish',PRICE)
        self.req(PANEL,data=dict(action='open',_csrf=publish['_csrf'],head=publish['head']),expected=409)
        self.change('publish',PRICE,expected=409)
        self.change('publish',PRICE,checked='yes')
        self.visible()
        self.change('open')
        self.visible(PRICE)
        self.change('publish',OTHER,checked='yes',expected=409)
        self.change('publish',OTHER,checked='yes',original='yes')
        self.visible(PRICE,OTHER)
        self.change('off',PRICE)
        self.visible(OTHER)
        self.change('close')
        self.visible()
        self.change('open')
        self.visible(OTHER)
        self.assertEqual(self.req(NEWS[:-1],expected=308),NEWS)
        self.assertEqual(self.req(NEWS+OTHER,expected=308),NEWS+OTHER+'/')
        for path in (NEWS+'inexistente/',NEWS+OTHER+'/extra/',PANEL+'?preview=inexistente'):
            self.req(path,expected=404)
        self.change('off',OTHER)
        self.visible()

    def test_roles_y_conflictos(self):
        for role in ('cliente','comercial',''):
            self.req(PANEL,role,expected=403)
        for role in ('editor','publicador'):
            self.req(PANEL,role,{'action':'prepare','_csrf':'local'},403)
        self.change('prepare')
        publish=self.form('publish',PRICE,'publicador')
        self.req(PANEL,'editor',dict(publish,checked='yes'),403)
        self.req(PANEL+'?edit='+PRICE,'publicador',expected=403)
        self.req(PANEL,'publicador',self.form('save',PRICE,'editor'),403)
        stale=dict(action='open',_csrf=publish['_csrf'],head=publish['head'])
        self.change('publish',PRICE,'publicador',checked='yes')
        self.req(PANEL,'publicador',stale,409)
        self.req(PANEL,'publicador',dict(publish,head=self.form('open')['head'],checked='yes'),409)
        self.req(PANEL,'editor',self.form('open'),403)
        self.change('open',role='publicador')
        self.req(PANEL,'editor',self.form('off',PRICE),403)
        self.visible(PRICE)

    def test_versiones_y_entrada(self):
        self.change('prepare')
        old_publish=self.form('publish',OTHER)
        self.change('publish',OTHER,checked='yes',original='yes')
        self.change('open')
        path=NEWS+OTHER+'/'
        previous=self.req(path)
        source='https://fuente.invalid/informe'
        new=dict(title='Reporte de ensayo',summary='Resumen del reporte',
                 body='## Nuevo apartado\n\nContenido de ensayo <em>literal</em>.',
                 sources=source+'\n'+source)
        for invalid in ({'sources':'http://fuente.invalid/'},{'sources':'https://user@fuente.invalid/'},
                        {'title':'dos\nlíneas'},{'summary':'x'*321},{'body':' '}):
            self.change('save',OTHER,'editor',expected=422,**dict(new,**invalid))
        self.change('save',OTHER,'editor',**new)
        preview=self.req(PANEL+'?preview='+OTHER,'publicador')
        self.assertIn('Reporte de ensayo',preview)
        self.assertIn('Comparar con la versión aprobada 1',preview)
        self.assertIn('<small>'+source+'</small>',preview)
        self.req(PANEL,'publicador',dict(old_publish,checked='yes'),409)
        self.assertEqual(previous,self.req(path))
        self.assertNotIn(new['title'],self.req('/llms.txt'))
        self.assertNotIn(new['title'],self.req(NEWS))
        self.change('publish',OTHER,'publicador',checked='yes')
        live=self.req(path)
        self.assertIn('<h2>Nuevo apartado</h2>',live)
        self.assertIn('&lt;em&gt;literal&lt;/em&gt;',live)
        self.assertNotIn('<em>literal</em>',live)
        self.assertEqual(live.count('href="'+source+'"'),1)
        self.assertIn(new['title'],self.req('/llms.txt'))
        self.assertNotIn('name="checked"',self.req(PANEL+'?preview='+OTHER+'&v=1'))
        self.change('restore',OTHER,'editor',version=1)
        self.assertEqual(live,self.req(path))
        self.assertIn('Borrador 3',self.req(PANEL))
        self.change('publish',OTHER,'publicador',checked='yes',original='yes')
        self.assertNotIn(new['title'],self.req(path))
        self.assertIn('Versión aprobada 3',self.req(PANEL))

    def test_nueva_noticia(self):
        self.change('prepare')
        note={'slug':'nota-de-prueba','title':'Cálculo & presupuesto','summary':'Un ejemplo.',
              'body':'Ejercicio de cálculo.','sources':'https://fuente.invalid/test'}
        data=self.form('save',role='editor')
        self.req(PANEL,'editor',dict(data,**dict(note,slug='Título sin formato')),422)
        self.req(PANEL,'editor',dict(data,**note),303)
        duplicate=self.req(PANEL,'editor',dict(data,**note),422)
        self.assertIn('dirección ya está en uso',duplicate)
        self.assertIn('Cálculo &amp; presupuesto',duplicate)
        slug=note['slug']
        self.req(NEWS+slug+'/',expected=404)
        self.change('publish',slug,checked='yes')
        self.change('open')
        page=self.req(NEWS+slug+'/')
        self.assertIn('Cálculo &amp; presupuesto',page)
        self.assertNotIn('id="n-cost"',page)
        self.assertIn('Publicación automática desactivada',self.req(PANEL))

    def test_reactivar_solo_la_ultima_aprobada(self):
        self.change('prepare')
        self.change('publish',PRICE,checked='yes')
        self.change('publish',OTHER,checked='yes',original='yes')
        self.change('open')
        path=NEWS+PRICE+'/'
        old=self.req(path)
        self.assertIn('id="n-cost"',old)
        draft=dict(title='Revisión privada',summary='Resumen privado',
                   body='Documento aún en edición.',sources='https://ejemplo.invalid/fuente')
        self.change('save',PRICE,'editor',**draft)
        self.assertNotIn('id="n-cost"',self.req(PANEL+'?preview='+PRICE))
        self.change('off',PRICE)
        self.visible(OTHER)
        resume=self.form('resume',PRICE,'publicador')
        self.req(PANEL,'editor',resume,403)
        self.req(PANEL,'publicador',dict(resume,version='2'),409)
        self.change('close')
        self.req(PANEL,'publicador',resume,409)
        self.change('resume',PRICE,'publicador')
        self.visible()
        self.change('open')
        self.visible(PRICE,OTHER)
        self.assertEqual(old,self.req(path))
        self.assertIn(draft['title'],self.req(PANEL+'?preview='+PRICE))
        self.assertNotIn(draft['title'],self.req('/llms.txt'))
        self.assertNotIn(draft['title'],self.req(NEWS))
        publish=self.form('publish',PRICE,'publicador')
        self.req(PANEL,'publicador',dict(publish,version='1',checked='yes'),409)
        self.change('publish',PRICE,'publicador',checked='yes')
        self.assertIn(draft['title'],self.req(path))
        self.assertNotIn('id="n-cost"',self.req(path))
        self.visible(PRICE,OTHER)

    def test_no_perder_el_texto_al_corregir_o_coeditar(self):
        self.change('prepare')
        draft=dict(title='Texto propio',summary='Un resumen.',
                   body='Dato pendiente </textarea><em>texto</em>',sources='http://ejemplo.invalid')
        data=self.form('save',PRICE,'editor')
        error=self.req(PANEL,'editor',dict(data,**draft),422)
        self.assertIn('línea 1',error)
        self.assertIn('Dato pendiente &lt;/textarea&gt;&lt;em&gt;',error)
        self.assertIn('Guardar borrador',error)
        self.assertNotIn('Dato pendiente',self.req(PANEL+'?preview='+PRICE))
        draft['sources']='https://ejemplo.invalid/informe'
        # Editar otra noticia no invalida los campos de este editor.
        self.change('save',OTHER,'editor',**dict(draft,title='Otra noticia'))
        saved=self.req(PANEL,'editor',dict(data,**draft),303)
        self.assertEqual(saved,PANEL+'?preview='+PRICE+'&v=2')
        rejected=self.req(PANEL,'editor',dict(data,**dict(draft,title='Versión en conflicto')),409)
        self.assertIn('Versión en conflicto',rejected)
        self.assertIn('readonly',rejected)
        self.assertNotIn('Guardar borrador',rejected)
        self.assertIn('Texto propio',self.req(saved))
        self.assertNotIn('Versión en conflicto',self.req(PANEL+'?preview='+PRICE))
        self.req(PANEL+'?preview='+PRICE+'&v=2abc',expected=404)
        self.req(PANEL+'?preview='+PRICE+'&edit='+PRICE,expected=400)
        self.visible()

    def test_fuentes_antes_de_aprobar_y_acceso_a_borradores(self):
        self.change('prepare')
        draft=dict(title='Reporte sectorial',summary='Dato en verificación.',
                   body='Contenido pendiente.',sources='')
        self.change('save',PRICE,'editor',**draft)
        page=self.req(PANEL+'?preview='+PRICE)
        self.assertIn('Faltan las fuentes',page)
        self.assertNotIn('name="checked"',page)
        self.assertNotIn('id="n-cost"',page)
        data=self.form('save',PRICE)
        self.req(PANEL,'publicador',dict(data,action='publish',version=2,checked='yes',original='yes'),409)
        for role in ('cliente','comercial',''):
            self.req(PANEL+'?preview='+PRICE,role,expected=403)
            self.req(PANEL+'?edit='+PRICE,role,expected=403)
        self.req(PANEL,'editor',dict(data,_csrf='',**draft),403)
        self.req(NEWS+PRICE+'/?preview=1',expected=404)
        self.visible()


    @unittest.skipUnless(sync_playwright and os.getenv('CI_QA_CHROMIUM'), 'Requiere Chromium local')
    def test_botones_y_calculo(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv('CI_QA_CHROMIUM'))
            page=browser.new_page(viewport={'width':390,'height':844},locale='es-CO',
                                  extra_http_headers={'X-QA':self.token,'X-Role':'admin'},
                                  reduced_motion='reduce',service_workers='block')
            page.set_default_timeout(5000)
            page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(self.local+'/') else r.abort())
            errors=[]
            page.on('pageerror',lambda error: errors.append(str(error)))
            try:
                page.goto(self.local+PANEL)
                page.get_by_role('button',name='Preparar noticias').click()
                control=page.get_by_role('button',name='Encender sección')
                self.assertEqual(control.count(),0)
                page.get_by_role('link',name='Elegir noticia').click()
                self.assertEqual(urlsplit(page.url).fragment,'elegir-noticia')
                page.locator('a[href$="?preview='+PRICE+'"]').click()
                page.get_by_role('link',name='Ir a la aprobación').click()
                self.assertEqual(urlsplit(page.url).fragment,'aprobar')
                page.locator('input[name="checked"]').check()
                page.get_by_role('button',name='Encender noticia').click()
                self.assertTrue(control.is_enabled())
                ready=page.locator('.n-head ul li')
                self.assertEqual(ready.count(),1)
                self.assertIn('Gasolina y ACPM en enero',ready.inner_text())
                control.click()
                page.locator('a[href="'+NEWS+'"]').first.click()
                page.locator('main a[href="'+NEWS+PRICE+'/"]').click()
                page.locator('#n-gal').wait_for()
                city=page.locator('#n-city')
                self.assertEqual(city.locator('option').count(),13)
                self.assertEqual(page.locator('.n-calc tbody tr').count(),13)
                def check_cost(value):
                    amount=page.locator('#n-cost strong').inner_text()
                    self.assertEqual(int(re.sub(r'\D','',amount)),value)
                for name,diesel,gasoline in [
                    ('Cartagena',318000,1758000), ('Ibagué',329000,1767000),
                    ('Pasto',329000,299000), ('Villavicencio',328000,1770000)
                ]:
                    city.select_option(label=name)
                    page.locator('#n-fuel').select_option(label='ACPM')
                    check_cost(diesel)
                    page.locator('#n-fuel').select_option(label='Gasolina corriente')
                    check_cost(gasoline)
                city.select_option(label='Manizales')
                page.locator('#n-fuel').select_option(label='ACPM')
                check_cost(334000)
                page.locator('#n-fuel').select_option(label='Gasolina corriente')
                check_cost(1770000)
                page.fill('#n-gal','10.5')
                check_cost(18585)
                city.select_option(label='Bogotá')
                page.locator('#n-fuel').select_option(label='ACPM')
                check_cost(3444)
                page.fill('#n-gal','0')
                check_cost(0)
                for invalid in ('-1','0.001','100000001',''):
                    page.fill('#n-gal',invalid)
                    self.assertEqual(page.locator('#n-cost strong').count(),0)
                    self.assertIn('galones',page.locator('#n-cost').inner_text())
                self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'))
                page.goto(self.local+PANEL)
                page.get_by_role('button',name='Apagar noticia').click()
                self.assertEqual(page.goto(self.local+NEWS).status,404)
                # Editar una noticia que tuvo una publicación previa. Corregir
                # un enlace debe conservar los cuatro campos del formulario.
                page.goto(self.local+PANEL)
                page.locator('a[href$="?edit='+PRICE+'"]').click()
                content=dict(title='Cambio editorial',summary='Resumen corregido',
                             body='## Texto revisado\n\nPárrafo con datos sintéticos.',
                             sources='http://ejemplo.invalid/informe')
                for field,value in content.items():
                    page.locator('[name="'+field+'"]').fill(value)
                save=page.get_by_role('button',name='Guardar borrador')
                save.click()
                page.get_by_role('alert').wait_for()
                for field,value in content.items():
                    self.assertEqual(page.locator('[name="'+field+'"]').input_value(),value)
                page.locator('[name="sources"]').fill('https://ejemplo.invalid/informe')
                save.click()
                page.locator('.n-diff summary').click()
                self.assertIn(content['title'],page.locator('.n-diff').inner_text())
                self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'))
                page.goto(self.local+PANEL)
                page.get_by_role('button',name='Encender versión aprobada 1').click()
                self.assertNotIn(content['title'],self.req(NEWS+PRICE+'/'))
                page.locator('a[href$="?preview='+PRICE+'"]').click()
                page.locator('input[name="checked"]').check()
                page.get_by_role('button',name='Publicar esta versión').click()
                page.get_by_role('link',name='Ver publicación').click()
                self.assertEqual(page.locator('.n-story h1').inner_text(),content['title'])
                self.assertEqual(page.locator('.n-sources a').get_attribute('href'),'https://ejemplo.invalid/informe')
                self.assertEqual(page.locator('#n-cost').count(),0)
                self.assertFalse(errors,errors)
            finally:
                browser.close()


if __name__=='__main__':
    unittest.main()
