"""Tienda privada y carrusel de la portada. Solo BD efímera y navegador sin tráfico de terceros."""
import os
from pathlib import Path
import subprocess
import unittest

import test_cms_editor as cms

class Contrato(unittest.TestCase):
    def test_no_admite_cobros_ni_eventos(self):
        archivo=Path(__file__).resolve().parents[1]/'production/pagos_tienda.php'
        script=r'''
        require $argv[1];
        $p=new CICentro\Tienda\WompiDesconectada();
        if($p->disponible())exit(1);
        $o=new CICentro\Tienda\OrdenAprobada('CI-PRUEBA-01',9500000);
        if($o->importes()!==['reference'=>'CI-PRUEBA-01','currency'=>'COP','amount-in-cents'=>9500000])exit(2);
        try{$p->iniciar($o);exit(3);}catch(LogicException $e){}
        try{$p->recibirEvento('APPROVED');exit(4);}catch(LogicException $e){}
        foreach([['X',1],['CI-PRUEBA-01',0],['CI-PRUEBA-01',-1]] as $a){
          try{new CICentro\Tienda\OrdenAprobada(...$a);exit(5);}catch(InvalidArgumentException $e){}
        }'''
        subprocess.run(['php','-r',script,str(archivo)],check=True)

@unittest.skipUnless(cms.base.PORT,'Requiere MariaDB de ensayo')
class Tienda(unittest.TestCase):
    setUpClass=classmethod(cms.Editorial.setUpClass.__func__)
    setUp,tearDown=cms.Editorial.setUp,cms.Editorial.tearDown
    login,stamp,mutate=cms.Editorial.login,cms.Editorial.stamp,cms.Editorial.mutate
    req,post,capture=cms.Editorial.req,cms.Editorial.post,cms.Editorial.capture

    def abrir(self):
        self.mutate('modules',modules=self.active+['tienda'])
        self.mutate('page',path='/tienda/',on='on',**self.catalog['pages']['/tienda/']['fields'])

    def test_seccion_privada_publicacion_y_apagado(self):
        anon=cms.base.client()
        self.req(anon,'/tienda/',status=404)
        self.assertNotIn('/tienda/',self.req(anon,'/'))
        self.abrir()
        self.req(anon,'/tienda/',status=404)
        self.post(self.admin,cms.URL,dict(action='preview',mode='draft'),dest='/')
        self.assertIn('data-preview',self.req(self.admin,'/tienda/'))
        self.assertIn('ti-articulos',self.req(self.admin,'/cotizar/'))
        self.assertNotIn('ti-articulos',self.req(anon,'/cotizar/'))
        self.assertNotIn('/tienda/',self.req(anon,'/sitemap.xml'))
        self.mutate('publish')
        self.assertIn('ti-shop',self.req(anon,'/tienda/'))
        self.assertIn('/tienda/',self.req(anon,'/sitemap.xml'))
        self.assertIn('/tienda/',self.req(anon,'/llms.txt'))
        self.assertGreaterEqual(self.req(anon,'/').count('href="/tienda/"'),2)
        self.mutate('page',path='/cotizar/',**self.catalog['pages']['/cotizar/']['fields'])
        self.mutate('publish')
        self.req(anon,'/tienda/',status=404)
        self.assertNotIn('/tienda/',self.req(anon,'/sitemap.xml'))
        self.assertNotIn('/tienda/',self.req(anon,'/'))

    @unittest.skipUnless(os.getenv('CI_QA_CHROMIUM'),'Requiere Chromium')
    def test_carrito_y_carrusel(self):
        from playwright.sync_api import sync_playwright
        self.abrir()
        self.post(self.admin,cms.URL,dict(action='preview',mode='draft'),dest='/')
        cookies=[dict(name=c.name,value=c.value,url=self.origin) for h in self.admin.handlers
                 if hasattr(h,'cookiejar') for c in h.cookiejar]
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['CI_QA_CHROMIUM'])
            p=browser.new_page(service_workers='block',reduced_motion='reduce',locale='es-CO')
            p.context.add_cookies(cookies)
            errors=[];external=[]
            p.on('pageerror',lambda e:errors.append(str(e)))
            def local(r):
                if r.request.url.startswith(self.origin+'/'):return r.continue_()
                external.append(r.request.url);r.abort()
            p.route('**/*',local)
            p.set_default_timeout(6000)
            output=os.getenv('CI_CAPTURE')
            def capture(name):
                if output:
                    p.evaluate('() => window.scrollTo({top:0,behavior:"instant"})');p.mouse.move(1,1)
                    path=Path(output);path.mkdir(parents=True,exist_ok=True)
                    p.screenshot(path=str(path/(name+'.png')),full_page=True,animations='disabled')
            p.goto(self.origin+'/tienda/')
            for width in [320,390,768,960,1440]:
                p.set_viewport_size(dict(width=width,height=900))
                p.evaluate('() => document.fonts.ready.then(()=>true)')
                self.assertLessEqual(p.evaluate('document.documentElement.scrollWidth'),width)
                if width in [390,1440]:capture('tienda'+str(width))
            p.fill('.ti-search input','filtracion')
            self.assertEqual(p.locator('.ti-item:visible').count(),2)
            p.select_option('.ti-search select','despacho')
            self.assertEqual(p.locator('.ti-item:visible').count(),0)
            p.fill('.ti-search input','')
            p.select_option('.ti-search select','')
            p.locator('[data-step="1"]').first.click()
            p.locator('.ti-shop li button').first.click()
            self.assertTrue(p.locator('.ti-request').is_hidden())
            p.locator('.ti-item input').first.fill('1.5')
            self.assertTrue(p.locator('.ti-request').is_hidden())
            for f in p.locator('.ti-item input').all():f.fill('12')
            self.assertEqual(p.locator('.ti-shop li').count(),8)
            capture('tienda-lista')
            p.locator('.ti-request').click()
            p.wait_for_url('**/cotizar/**')
            self.assertEqual(p.locator('[name=linea]').first.input_value(),'suministros')
            lines=p.locator('[name=notas]').first.input_value().splitlines()
            self.assertEqual(len(lines),8)
            self.assertTrue(all(line.endswith(' × 12') for line in lines))
            self.assertTrue(p.locator('#cp-options').evaluate('n=>n.open'))
            capture('tienda-cotizar')
            p.goto(self.origin+'/tienda/')
            p.goto(self.origin+'/cotizar/?linea=suministros#lista=filtro:20000')
            self.assertEqual(p.locator('[name=notas]').first.input_value(),'')
            orders=set()
            for w in [320,390,768,1440]:
                p.set_viewport_size(dict(width=w,height=900))
                p.goto(self.origin+'/')
                p.locator('.si-track').scroll_into_view_if_needed()
                links=tuple(p.locator('.si-track a').evaluate_all('els=>els.map(a=>a.pathname)'))
                self.assertEqual(len(set(links)),10)
                orders.add(links)
                self.assertEqual(p.locator('.si-play').inner_text(),'Reproducir')
                self.assertEqual(p.locator('.si-track').evaluate('n=>n.scrollLeft'),0)
                p.locator('.si-next').click()
                self.assertGreater(p.locator(".si-track").evaluate("n=>n.scrollLeft"),10)
                self.assertLessEqual(p.evaluate('document.documentElement.scrollWidth'),w)
            self.assertGreater(len(orders),1)
            p.emulate_media(reduced_motion='no-preference')
            p.goto(self.origin+'/')
            p.mouse.move(0,0)
            p.locator('.si-rail').scroll_into_view_if_needed()
            p.wait_for_timeout(900);self.assertGreater(p.locator(".si-track").evaluate("n=>n.scrollLeft"),6)
            p.locator('.si-play').click()
            self.assertEqual(p.locator('.si-play').inner_text(),'Reproducir')
            p.locator('.si-play').click()
            p.locator('.si-track a').first.focus()
            self.assertEqual(p.locator('.si-play').inner_text(),'Reproducir')
            self.assertEqual(errors,[])
            self.assertEqual(external,[])
            browser.close()
