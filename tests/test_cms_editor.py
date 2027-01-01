"""Edición de contenido con la aplicación real, segundo factor y una BD local efímera.

CI_QA_MYSQL_PORT=3395 PYTHONPATH=tests python -B -m unittest -v test_cms_editor
Para comprobar el navegador, define CI_QA_CHROMIUM con la ruta del ejecutable.
"""
from html import unescape
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

sys.path.insert(0,str(Path(__file__).resolve().parent))
import access as base

URL='/admin/contenido'
ORIGIN='https://cicentro.com.co'


@unittest.skipUnless(base.PORT,'Falta un puerto local de ensayo.')
class Editorial(unittest.TestCase):
    req=base.Access.req
    post=base.Access.post
    capture=base.Access.capture

    @classmethod
    def setUpClass(cls):
        fixture=base.Access()
        cls.addClassCleanup(fixture.doCleanups)
        config=(base.CONFIG.replace('https://ejemplo.invalid',ORIGIN)
            .replace("'indexed'=>false,'app'=>'pulso'",
                     "'indexed'=>true,'app'=>'site','pqr'=>'https://ejemplo.invalid/pqr','notify'=>[]"))
        with patch.object(base,'CONFIG',config):
            fixture.setUp()
        cls.origin,cls.dir,cls.mail=fixture.origin,fixture.dir,fixture.mail
        cls.sql,cls.log=staticmethod(fixture.sql),fixture.log
        app=cls.dir/'app'
        subprocess.run([sys.executable,'-B',str(base.ROOT.parent/'build.py'),'--live','--tienda-cms',
                        '--host',ORIGIN,'--out',str(app/'pages')],check=True,stdout=subprocess.DEVNULL)
        cls.catalog=json.loads((app/'pages/catalog.json').read_text())
        shutil.move(app/'pages/assets',cls.dir/'web/assets')
        shutil.copy2(app/'console.css',cls.dir/'web/assets/console.css')
        cls.password=secrets.token_hex(18)
        cls.clients={}
        cls.sql("""
        $db->exec(file_get_contents("app/cms.sql"));
        $q=$db->prepare('INSERT INTO users(name,email,role,password_hash) VALUES(?,?,?,?)');
        foreach(['admin','comercial','editor','publicador'] as $role)
            $q->execute(['Ensayo',$role.'@example.invalid',$role,password_hash('"""+cls.password+"""',PASSWORD_DEFAULT)]);
        """)
        initial=json.loads(cls.sql("echo $db->query('SELECT snapshot FROM cms_versions WHERE id=1')->fetchColumn();"))
        cls.active=[key for key,on in initial['modules'].items() if on and key in cls.catalog['modules']]

    def login(self,role):
        if role not in self.clients:
            c=base.client()
            email=role+'@example.invalid'
            self.post(c,'/ingresar',dict(email=email,password=self.password),dest='/verificar')
            code=self.capture(email,r'\b(\d{8})\b')
            self.post(c,'/verificar',dict(code=code),dest='/admin')
            self.clients[role]=c
        return self.clients[role]

    def setUp(self):
        self.sql("$db->exec('UPDATE cms_head SET draft=1,published=1');")
        self.admin=self.login('admin')

    def tearDown(self):
        self.assertNotRegex(self.log.read_text(),r'PHP (Warning|Fatal error)|CIC .*cms.php:')

    def stamp(self,c=None):
        return re.search('name="stamp" value="([0-9-]+)"',self.req(c or self.admin,URL))[1]

    def mutate(self,action,*,c=None,stamp=None,status=303,modules=None,**fields):
        c=c or self.admin
        form=base.AccessForm(self.req(c,URL))
        params=[('action',action),('stamp',stamp or self.stamp(c)),('_csrf',form.fields['_csrf']['value'])]
        if modules:
            params.extend(('modules[]',s) for s in modules)
        return self.req(c,URL,params+list(fields.items()),status,URL if status==303 else None)

    def versions(self):
        return int(self.sql("echo $db->query('SELECT COUNT(*) FROM cms_versions')->fetchColumn();"))

    def test_lastmod_solo_tras_publicar(self):
        import xml.etree.ElementTree as ET
        def dates():
            xml=ET.fromstring(self.req(base.client(),'/sitemap.xml'))
            return {urlsplit(el.findtext('{*}loc')).path:el.findtext('{*}lastmod') for el in xml}
        before=dates()
        self.assertTrue(before and all(before.values()))
        self.mutate('page',path='/',title='Cambio público real',lead='Contenido nuevo en portada')
        self.assertEqual(dates(),before)
        self.mutate('publish')
        after=dates()
        self.assertEqual([k for k in before if before[k]!=after[k]],['/'])
        self.assertEqual(dates(),after)

    def test_descartar_es_privado_confirmado_y_auditable(self):
        self.mutate('modules',modules=self.active+['pulso'])
        before=self.versions()
        draft=self.stamp().split('-')[0]
        self.req(base.client(),'/pulso/',status=404)
        self.req(self.login('comercial'),URL,status=403)
        editor=self.login('editor')
        self.assertNotIn('value="discard"',self.req(editor,URL))
        self.mutate('discard',c=editor,confirmar=draft,status=403)
        self.req(self.admin,URL,{'action':'discard','stamp':self.stamp(),'confirmar':draft},403)
        self.mutate('discard',status=422)
        self.mutate('discard',confirmar='otro',status=422)
        self.post(self.admin,URL,{'action':'preview','mode':'draft'},dest='/')
        self.req(self.admin,'/pulso/')
        self.mutate('discard',confirmar=draft)
        self.assertEqual(self.stamp().split('-')[:2],['1','1'])
        self.assertEqual(self.versions(),before)
        self.req(self.admin,'/pulso/',status=404)
        self.assertIn('Sin cambios pendientes',self.req(self.admin,URL))
        self.assertIn('Borrador '+draft,self.req(self.admin,'/admin/actividad?evento=descart'))
        self.mutate('discard',confirmar=draft,status=422)
        self.mutate('rollback',version=draft,status=422)

    def test_concurrencia_y_retorno_al_mismo_estado(self):
        old=self.stamp()
        editor=self.login('editor')
        self.mutate('modules',c=editor,modules=self.active+['pulso'])
        stale=self.stamp()
        self.mutate('page',c=editor,path='/',title='Otro título',lead='Nueva introducción')
        self.mutate('discard',stamp=stale,confirmar=stale.split('-')[0],status=422)
        self.assertIn('Otro título',self.req(self.admin,URL))
        self.mutate('discard',c=self.login('publicador'),confirmar=self.stamp().split('-')[0])
        self.mutate('modules',stamp=old,modules=self.active+['pulso'],status=422)
        self.assertEqual(self.stamp().split('-')[:2],['1','1'])

    def test_sin_cambios_y_reversion_de_la_ultima_diferencia(self):
        total=self.versions()
        fields=self.catalog['pages']['/']['fields']
        self.mutate('modules',modules=self.active)
        self.mutate('page',path='/',**fields)
        self.assertEqual(self.versions(),total)
        self.mutate('modules',modules=self.active+['pulso'])
        self.mutate('modules',modules=self.active+['pulso'])
        self.mutate('page',path='/',**fields)
        self.assertEqual(self.versions(),total+1)
        self.mutate('modules',modules=self.active)
        self.assertEqual(self.versions(),total+1)
        self.assertEqual(self.stamp().split('-')[:2],['1','1'])
        self.mutate('page',path='/',title='Una prueba',lead='Otra prueba')
        self.mutate('page',path='/',**fields)
        self.assertEqual(self.versions(),total+2)
        self.assertEqual(self.stamp().split('-')[:2],['1','1'])
        self.mutate('publish',status=422)

    def test_borrador_heredado_identico_no_se_publica(self):
        self.sql("""
          $db->exec("INSERT INTO cms_versions(kind,created_at,summary,snapshot)
              SELECT 'borrador',UTC_TIMESTAMP(),'Ensayo',snapshot FROM cms_versions WHERE id=1");
          $db->exec('UPDATE cms_head SET draft='.(int)$db->lastInsertId());
        """)
        current=self.versions()
        page=self.req(self.admin,URL)
        self.assertIn('coincide con la versión pública',page)
        self.assertIn('value="discard"',page)
        self.assertNotIn('value="publish"',page)
        self.mutate('publish',status=422)
        self.mutate('discard',confirmar=self.stamp().split('-')[0])
        self.assertEqual(self.versions(),current)

    def test_restaurar_no_sobrescribe_el_borrador_compartido(self):
        self.mutate('page',path='/',title='Título publicado A',lead='Presentación del catálogo A')
        self.mutate('publish')
        self.assertIn('Título publicado A',unescape(self.req(base.client(),'/')))
        self.mutate('page',c=self.login('editor'),path='/',title='Título privado B',lead='Presentación del catálogo B')
        draft=self.stamp().split('-')[0]
        self.mutate('rollback',c=self.login('publicador'),version=1)
        current=self.stamp().split('-')[:2]
        self.assertEqual(current[0],draft)
        self.assertNotEqual(current[1],draft)
        self.assertNotRegex(unescape(self.req(base.client(),'/')),r'Título publicado A|Título privado B')
        self.post(self.admin,URL,{'action':'preview','mode':'draft'},dest='/')
        self.assertIn('Título privado B',unescape(self.req(self.admin,'/')))
        self.mutate('discard',confirmar=draft)
        self.assertEqual(self.stamp().split('-')[:2],[current[1],current[1]])
        self.assertNotIn('Título privado B',unescape(self.req(self.admin,'/')))

    def test_filtros_independientes_y_dependencias(self):
        self.mutate('modules',modules=[s for s in self.active if s!='sectores']+['pulso'])
        def paths(query):
            section=self.req(self.admin,URL+query).split('id="paginas"',1)[1].split('</section>',1)[0]
            links=base.AccessForm(section).links
            return {parse_qs(urlsplit(k).query)['editar'][0] for k in links if 'editar=' in k}
        all_paths=paths('')
        self.assertEqual(all_paths,set(self.catalog['pages']))
        self.assertEqual(paths('?publica=no&borrador=si'),{'/pulso/'})
        self.assertEqual(paths('?borrador=si')|paths('?borrador=no'),all_paths)
        self.assertEqual(paths('?publica=si&borrador=no'),{p for p in all_paths if p.startswith('/sectores/')})
        self.assertNotIn('/pulso/',paths('?publica=no&borrador=no'))
        self.mutate('discard',confirmar=self.stamp().split('-')[0])
        self.assertIn('Ninguna página',self.req(self.admin,URL+'?publica=no&borrador=si'))
        self.assertEqual(paths('?publica[]=si&borrador=otro'),all_paths)
        self.assertIn('publica=no&amp;borrador=si#paginas',self.req(self.admin,URL+'?editar=%2Fpulso%2F&publica=no&borrador=si'))

    @unittest.skipUnless(os.getenv('CI_QA_CHROMIUM'),'Navegador local opcional')
    def test_uso_con_teclado_y_diseno_adaptable(self):
        from playwright.sync_api import sync_playwright
        self.mutate('modules',modules=self.active+['pulso'])
        cookies=[dict(name=c.name,value=c.value,url=self.origin) for h in self.admin.handlers
                 if hasattr(h,'cookiejar') for c in h.cookiejar]
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['CI_QA_CHROMIUM'])
            page=browser.new_page(service_workers='block',reduced_motion='reduce')
            page.context.add_cookies(cookies)
            page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(self.origin+'/') else r.abort())
            page.set_default_timeout(8000)
            page.goto(self.origin+URL)
            for w in (1440,768,390,320):
                page.set_viewport_size({'width':w,'height':900})
                page.evaluate('document.fonts.ready')
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth<=window.innerWidth'),w)
            for f in ('publica','borrador'):
                self.assertEqual(page.locator('select[name='+f+']').input_value(),'')
            page.locator('select[name=publica]').select_option('no')
            page.locator('select[name=borrador]').select_option('si')
            page.get_by_role('button',name='Filtrar páginas').press('Enter')
            page.locator('#paginas a[href*="editar="]').click()
            page.get_by_role('link',name='Volver al catálogo').click()
            page.locator('input[name=confirmar]').press('Space')
            page.get_by_role('button',name='Descartar borrador').press('Enter')
            page.get_by_text('Sin cambios pendientes.',exact=False).first.wait_for()
            self.assertEqual(page.locator('input[name=confirmar]').count(),0)
            browser.close()

if __name__=='__main__':
    unittest.main()
