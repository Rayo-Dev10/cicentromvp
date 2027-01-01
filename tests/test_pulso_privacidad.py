"""Recorre invitación, acceso y cuenta con datos ficticios y correo local interceptado."""
import hashlib
import secrets
import shutil
import unittest
try:
    from . import access
except ImportError:
    import access


PRIVACY = 'https://cicentro.com.co/privacidad/'
RIGHTS = PRIVACY + '#derechos'
TERMS = 'https://cicentro.com.co/legal/#ci-pulso'
PQRS = 'https://cicentro.com.co/pqr/'
ACCESS_EMAIL = 'liderlogistica@cicentro.com.co'
DATA_EMAIL = 'lidercomercial@cicentro.com.co'


@unittest.skipUnless(access.PORT, 'Se necesita CI_QA_MYSQL_PORT para MariaDB local.')
class AccessNotices(unittest.TestCase):
    def setUp(self):
        self.app = access.Access('test_access')
        self.addCleanup(self.app.doCleanups)
        self.app.setUp()
        self.staff, self.customer = access.client(), access.client()

    def check_notice(self, html, form):
        links = access.AccessForm(html).links
        for url in (PRIVACY, RIGHTS, TERMS):
            self.assertIn('noreferrer', links[url]['rel'].split())
            self.assertLess(html.index(url), html.index(form))
        self.assertIn('registros electrónicos disponibles', html)

    def first_admin(self):
        app = self.app
        password = secrets.token_hex(16)
        app.post(self.staff, '/inicializar', dict(email=access.ADMIN, code=app.install_code,
                 newpassword=password, repeat=password), dest='/ingresar')
        self.assertFalse((app.dir/'activation.txt').exists())
        app.req(self.staff, '/inicializar', status=404)
        app.post(self.staff, '/ingresar', dict(email=access.ADMIN, password=password), dest='/verificar')
        otp = app.capture(access.ADMIN, r'\b(\d{8})\b')
        app.post(self.staff, '/verificar', dict(code=otp), dest='/admin')

    def test_pulso_invite_and_account(self):
        app = self.app
        for path in ('/ingresar', '/activar'):
            self.check_notice(app.req(self.customer, path), 'name="email"')
        self.first_admin()
        route = '/admin/usuarios'
        self.check_notice(app.req(self.staff, route), 'name="action" value="create"')
        app.post(self.staff, route, dict(action='create', name='Prueba', email=access.CLIENT,
                 role='cliente', confirm_mail=1), dest=route)
        invite = app.mail.read_text()
        for text in (RIGHTS, TERMS, PRIVACY+'\n', ACCESS_EMAIL, DATA_EMAIL, PQRS, 'supresión',
                     'registros electrónicos disponibles', 'no elimina las remisiones'):
            self.assertIn(text, invite)
        code = app.capture(access.CLIENT, r'\b([0-9a-f]{48})\b')
        password = secrets.token_hex(16)
        app.post(self.customer, '/activar', dict(email=access.CLIENT, code=code, password='00000000',
                 newpassword=password, repeat=password), dest='/ingresar')
        app.post(self.customer, '/ingresar', dict(email=access.CLIENT, password=password), dest='/entregas')
        account = app.req(self.customer, '/cuenta')
        self.check_notice(account, 'name="password"')
        links = access.AccessForm(account).links
        for link in (PQRS, 'mailto:'+ACCESS_EMAIL, 'mailto:'+DATA_EMAIL):
            self.assertIn(link, links)
        self.assertIn('no elimina las remisiones', account)
        self.assertIn('supresión', account)
        for href in links:
            for secret in (access.CLIENT, password, code):
                self.assertNotIn(secret, href)

    def test_site_owner_first_login_opens_private_news(self):
        app = self.app
        (app.dir/'config.php').write_text(access.CONFIG.replace("'app'=>'pulso'", "'app'=>'site'")
                                          .replace('ejemplo.invalid', 'cicentro.com.co'))
        (app.dir/'app/db.php').rename(app.dir/'app/connection.php')
        shutil.copy(access.ROOT/'oficial/db.php', app.dir/'app/db.php')
        (app.dir/'web/index.php').rename(app.dir/'app/site.php')
        shutil.copy(access.ROOT/'oficial/index.php', app.dir/'web/oficial.php')
        (app.dir/'web/index.php').write_text("""<?php
        $_SERVER['HTTP_HOST']='cicentro.com.co';
        $_SERVER['HTTPS']='on';
        require __DIR__.'/oficial.php';
        """)
        pages = app.dir/'app/pages'
        pages.mkdir(exist_ok=True)
        (pages/'catalog.json').write_text('{"pages":{},"modules":{},"origin":"https://cicentro.com.co"}')
        app.sql('$db->exec(file_get_contents("app/cms.sql"));')
        marker = app.dir/'first-owner.sha256'
        marker.write_text(hashlib.sha256(access.ADMIN.lower().encode()).hexdigest())
        password = secrets.token_hex(16)
        fields = dict(code=app.install_code, newpassword=password, repeat=password)
        app.post(self.staff, '/inicializar', dict(fields, email=access.CLIENT), status=422)
        self.assertTrue(marker.exists())
        self.assertTrue((app.dir/'activation.txt').exists())
        self.assertFalse(app.mail.exists())
        self.assertEqual(app.sql('echo $db->query("SELECT COUNT(*) FROM users")->fetchColumn();'), '0')
        app.post(self.staff, '/inicializar', dict(fields, email=access.ADMIN.upper()), dest='/ingresar')
        app.req(self.staff, '/inicializar', status=404)
        app.post(self.staff, '/ingresar', dict(email=access.ADMIN, password=password), dest='/verificar')
        otp = app.capture(access.ADMIN, r'\b(\d{8})\b')
        app.post(self.staff, '/verificar', dict(code='00000000'), status=422)
        app.req(self.staff, '/admin/noticias', status=303, dest='/ingresar')
        self.assertTrue(marker.exists())
        self.assertEqual(app.sql("""echo $db->query("SELECT COUNT(*) FROM information_schema.TABLES
            WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='news_items'")->fetchColumn();"""), '0')
        app.post(self.staff, '/verificar', dict(code=otp), dest='/admin/noticias')
        self.assertFalse(marker.exists())
        self.assertFalse((app.dir/'activation.txt').exists())
        panel = app.req(self.staff, '/admin/noticias')
        self.assertNotIn('Preparar noticias', panel)
        slugs = app.sql("""echo implode("\\n",$db->query("SELECT i.slug FROM news_items i
            JOIN news_revisions r ON r.slug=i.slug AND r.version=i.draft
            WHERE i.enabled=0 AND i.live IS NULL AND r.title<>''")->fetchAll(PDO::FETCH_COLUMN));""").splitlines()
        self.assertEqual(len(slugs), 2)
        self.assertEqual(app.sql('echo $db->query("SELECT enabled FROM news_settings WHERE id=1")->fetchColumn();'), '0')
        app.req(self.customer, '/noticias/', status=404)
        for slug in slugs:
            self.assertIn('/admin/noticias?preview='+slug, panel)
            app.req(self.customer, '/noticias/'+slug+'/', status=404)

    def test_site_initialization_and_separate_panel(self):
        # Reproduce las dos entradas PHP oficiales en bucle local, sin enviar correo.
        app = self.app
        (app.dir/'config.php').write_text(access.CONFIG.replace("'app'=>'pulso'", "'app'=>'site'")
                                          .replace('ejemplo.invalid', 'cicentro.com.co'))
        (app.dir/'app/db.php').rename(app.dir/'app/connection.php')
        shutil.copy(access.ROOT/'oficial/db.php', app.dir/'app/db.php')
        (app.dir/'web/index.php').rename(app.dir/'app/site.php')
        shutil.copy(access.ROOT/'oficial/index.php', app.dir/'web/oficial.php')
        (app.dir/'web/index.php').write_text("""<?php
        $_SERVER['HTTP_HOST']='cicentro.com.co';
        $_SERVER['HTTPS']='on';
        require __DIR__.'/oficial.php';
        """)
        self.first_admin()
        app.req(self.staff, '/admin', status=303, dest='/admin/contenido')
        for path in ('/admin/usuarios', '/cuenta'):
            self.assertNotIn(TERMS, app.req(self.staff, path))
        self.assertNotIn(TERMS, app.req(self.customer, '/ingresar'))


if __name__ == '__main__':
    unittest.main()
