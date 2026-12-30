"""Recorrido real de acceso en un entorno de pruebas sin correo externo.

CI_QA_MYSQL_PORT=3308 python -B tests/access.py -v
Requiere PHP CLI con PDO MySQL, mbstring y mail, un sistema POSIX y un motor de
ensayo local con privilegios para crear y eliminar una base efímera. Opcionales:
CI_QA_MYSQL_USER, CI_QA_MYSQL_PASS. Solo usa datos sintéticos y bucle local.
"""
import http.cookiejar
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from urllib import request, parse, error

ROOT=Path(__file__).resolve().parents[1]/'production'
PORT=os.environ.get('CI_QA_MYSQL_PORT')
DB=r"""
$n=getenv('CI_ACCESS_TEST');
if (!preg_match('/^access_[a-f0-9]{24}$/D',$n)) exit(1);
$db=new PDO('mysql:host=127.0.0.1;port='.(int)getenv('CI_QA_MYSQL_PORT').';charset=utf8mb4',
    getenv('CI_QA_MYSQL_USER') ?: 'root',getenv('CI_QA_MYSQL_PASS') ?: '',
    [PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);
"""
CONFIG="""<?php
return ['dsn'=>'mysql:host=127.0.0.1;port='.(int)getenv('CI_QA_MYSQL_PORT').';dbname='.getenv('CI_ACCESS_TEST').';charset=utf8mb4',
        'dbuser'=>getenv('CI_QA_MYSQL_USER')?:'root','key'=>getenv('CI_FAKE_KEY'),
        'origin'=>'https://ejemplo.invalid','indexed'=>false,'app'=>'pulso'];
"""
ADMIN='admin@example.invalid'
CLIENT='cliente@example.invalid'
PROFILE='perfil.qa@example.com'
SANDBOX='https://pruebas-pulso.rayogestion.com'
CUSTOMERS='https://pulso.rayogestion.com'


class AccessForm(HTMLParser):
    def __init__(self,html):
        super().__init__()
        self.links={}
        self.fields={}
        self.feed(html)
        self.close()

    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='a' and 'href' in attrs:self.links[attrs['href']]=attrs
        if tag=='input' and 'name' in attrs:self.fields[attrs['name']]=attrs


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None


def client():
    return request.build_opener(request.ProxyHandler({}), NoRedirect(),
                                request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


@unittest.skipUnless(PORT,'Falta un puerto local de ensayo.')
class Access(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir=d=Path(tmp.name)
        self.env=dict(os.environ, CI_ACCESS_TEST='access_'+secrets.token_hex(12),
                      CI_FAKE_KEY=secrets.token_hex(32),MAIL_FOLDER=tmp.name)
        def run(sql):
            return subprocess.run(['php','-r',DB+sql],env=self.env,cwd=d,check=True,
                                  capture_output=True,text=True).stdout
        self.sql=lambda s:run('$db->exec("USE `$n`");'+s)
        run('$db->exec("CREATE DATABASE `$n` CHARACTER SET utf8mb4");')
        self.addCleanup(run,'$db->exec("DROP DATABASE `$n`");')
        shutil.copytree(ROOT,d/'app',ignore=shutil.ignore_patterns('index.php'))
        (d/'web').mkdir()
        shutil.copy(ROOT/'index.php',d/'web/index.php')
        (d/'config.php').write_text(CONFIG)
        self.install_code=secrets.token_hex(24)
        (d/'activation.txt').write_text(self.install_code)
        (d/'connection.txt').write_text(self.env.get('CI_QA_MYSQL_PASS',''))
        for name in ['common','pulso']:
            self.sql('$db->exec(file_get_contents("app/'+name+'.sql"));')
        self.mail=d/'mail'
        stub=d/'capturar'
        stub.write_text('#!/bin/sh\nset -eu\numask 077\n[ ! -f "$MAIL_FOLDER/rechazar" ] || exit 1\ncat > "$MAIL_FOLDER/mail"\n')
        stub.chmod(0o700)
        with socket.socket() as s:
            s.bind(('127.0.0.1',0))
            port=s.getsockname()[1]
        self.origin=f'http://127.0.0.1:{port}'
        self.log=d/'php.log'
        with self.log.open('wb') as log:
            srv=subprocess.Popen(['php','-d','sendmail_path='+str(stub),'-d','session.save_path='+str(d),
                                  '-S',f'127.0.0.1:{port}','index.php'],cwd=d/'web',env=self.env,
                                 stdout=log,stderr=log)
        self.addCleanup(srv.wait,5)
        self.addCleanup(srv.terminate)
        for _ in range(40):
            try:
                with socket.create_connection(('127.0.0.1',port),.3):break
            except OSError:
                time.sleep(.05)
        else:self.fail('El servidor de ensayo no inició.')

    def req(self,agent,path,params=None,status=200,dest=None):
        data=None if params is None else parse.urlencode(params).encode()
        try:resp=agent.open(request.Request(self.origin+path,data=data),timeout=15)
        except error.HTTPError as ex:resp=ex
        with resp:
            self.assertEqual(resp.status,status,path)
            if dest is not None:self.assertEqual(resp.headers.get('Location'),dest,path)
            return resp.read().decode('utf8')

    def post(self,agent,path,params,status=303,dest=None):
        html=self.req(agent,path)
        token=re.search(r'name="_csrf" value="([a-f0-9]{64})"',html)
        self.assertIsNotNone(token,path)
        return self.req(agent,path,dict(params,_csrf=token[1]),status,dest)

    def capture(self,email,pattern):
        msg=self.mail.read_text()
        self.mail.unlink()
        self.assertIn('To: '+email,msg)
        self.assertNotIn('00000000',msg)
        if email==CLIENT:self.assertIn('https://ejemplo.invalid/activar',msg)
        match=re.search(pattern,msg)
        self.assertIsNotNone(match)
        return match[1]

    def profile(self,origin,training=False):
        """La identidad del portal es simulada. Todas las peticiones van a self.origin en 127.0.0.1."""
        config=CONFIG.replace('https://ejemplo.invalid',origin)
        if training:config=config.replace("'app'=>'pulso'","'app'=>'pulso','training'=>true")
        (self.dir/'config.php').write_text(config)
        code='ab'+secrets.token_hex(23)
        pw='Perfil de ensayo '+secrets.token_hex(12)
        self.sql(f"""
            $db->prepare("INSERT INTO users (name,email,role,invite_hash,invite_until)
                 VALUES ('Prueba local',?,'cliente',?,DATE_ADD(NOW(),INTERVAL 1 DAY))")
               ->execute(['{PROFILE}',hash('sha256','{code}')]);
        """)
        return dict(email=PROFILE,code=code,password='00000000',newpassword=pw,repeat=pw)

    def assert_private(self,html,form):
        for value in form.values():
            self.assertFalse(value.lower() in html.lower(),'La respuesta reprodujo un dato del formulario.')

    def test_wrong_portal_never_forwards_credentials(self):
        person=client()
        form=self.profile(CUSTOMERS)
        expected={SANDBOX+'/activar',SANDBOX+'/ingresar'}
        for path in ['/activar','/ingresar']:
            with self.subTest(path=path):
                page=self.req(person,path)
                self.assertNotIn(SANDBOX,page)
                self.assertNotIn('training-banner',page)
                fields=dict(form) if path=='/activar' else dict(password=form['newpassword'])
                fields['email']='  '+PROFILE.upper()+'  '
                error_page=self.post(person,path,fields,422)
                self.assert_private(error_page,form)
                self.assertIn('Estás en el portal de clientes',error_page)
                links=AccessForm(error_page).links
                self.assertEqual({url for url in links if parse.urlsplit(url).netloc},expected)
                for target in expected:
                    self.assertIn('noreferrer',links[target].get('rel','').split())
                self.assertIn('/ingresar',links)
                self.assertIn('name="password"',self.req(person,'/ingresar'))
        self.assertEqual(self.sql('echo $db->query("SELECT COUNT(*) FROM users WHERE invite_hash IS NOT NULL AND password_hash IS NULL")->fetchColumn();'),'1')
        self.req(person,'/entregas',status=303,dest='/ingresar')
        self.assertFalse(self.mail.exists())

    def test_other_origin_keeps_demo_links_private(self):
        person=client()
        form=self.profile('https://ejemplo.invalid')
        for path in ['/activar','/ingresar']:
            page=self.post(person,path,form,422)
            self.assertIn('usa el enlace de tu invitación',page)
            self.assertNotIn(SANDBOX,page)
            self.assertIn(path,AccessForm(page).links)
            self.assert_private(page,form)
        self.assertFalse(self.mail.exists())

    def test_training_activation_validation_retry_and_login(self):
        person=client()
        form=self.profile(SANDBOX,training=True)
        welcome=self.req(person,'/ingresar')
        self.assertIn('Modo de prueba',welcome)
        self.assertIn('/activar',AccessForm(welcome).links)
        initial=dict(email=PROFILE,password=form['password'])
        wrong=self.post(person,'/ingresar',initial,422)
        self.assertIn('Primero activa tu cuenta',wrong)
        self.assert_private(wrong,form)
        self.assertTrue({'/activar','/ingresar'}<=AccessForm(wrong).links.keys())
        page=self.req(person,'/activar')
        self.assertIn('48 caracteres',page)
        fields=AccessForm(page).fields
        self.assertNotIn('maxlength',fields['code'],'El navegador cortaría un código pegado con espacios.')
        for key in ['newpassword','repeat']:
            self.assertEqual(fields[key].get('minlength'),'15')
            self.assertEqual(fields[key].get('maxlength'),'72')
            self.assertEqual(fields[key].get('type'),'password')
        code=form['code']
        tests=[
            ('perfil',dict(email='otro.qa@example.com'),'48 caracteres'),
            ('incompleto',dict(code=code[:-1]),'48 caracteres'),
            ('inicial',dict(password='incorrecta'),'48 caracteres'),
            ('repetición',dict(repeat='No coincide con la nueva'),'deben coincidir'),
            ('longitud',dict(newpassword='Muy corta',repeat='Muy corta'),'15 caracteres'),
            ('variedad',dict(newpassword='a'*20,repeat='a'*20),'cinco o más'),
            ('bytes',dict(newpassword='áéíóú'*8,repeat='áéíóú'*8),'72 bytes'),
        ]
        for case,changes,message in tests:
            with self.subTest(case=case):
                error_page=self.post(person,'/activar',dict(form,**changes),422)
                self.assertIn(message,error_page)
                self.assertIn('role="alert"',error_page)
                self.assert_private(error_page,form)
                self.assertTrue({'/activar','/ingresar'}<=AccessForm(error_page).links.keys())
        self.assertFalse(self.mail.exists())
        self.req(person,'/entregas',status=303,dest='/ingresar')
        pasted=' \ufeff'+code[:12]+' \n'+code[12:24]+'\u200b'+code[24:36]+'\u00a0'+code[36:]+'\t '
        self.post(person,'/activar',dict(form,code=pasted.upper(),email=' '+PROFILE.upper()+' '),dest='/ingresar')
        receipt=self.req(person,'/ingresar')
        self.assertIn('Cuenta activada',receipt)
        self.assert_private(receipt,form)
        self.assertNotIn('Cuenta activada',self.req(person,'/ingresar'))
        self.assertIn('48 caracteres',self.post(person,'/activar',form,422))
        bad_login=self.post(person,'/ingresar',dict(email=PROFILE,password='otra clave de prueba'),422)
        self.assertTrue({'/ingresar','/activar'}<=AccessForm(bad_login).links.keys())
        self.post(person,'/ingresar',dict(email=PROFILE,password=form['newpassword']),dest='/entregas')
        deliveries=self.req(person,'/entregas')
        self.assertIn('Modo de prueba',deliveries)
        self.assertIn('no tiene proyectos',deliveries)
        self.assertEqual(self.sql('echo $db->query("SELECT COUNT(*) FROM users WHERE invite_hash IS NULL AND invite_until IS NULL AND password_hash IS NOT NULL AND last_login IS NOT NULL")->fetchColumn();'),'1')
        self.assertFalse(self.mail.exists())

    def test_access(self):
        staff,person=client(),client()
        admin_pw=secrets.token_hex(16)
        self.post(staff,'/inicializar',dict(code=self.install_code,email=ADMIN,
                  newpassword=admin_pw,repeat=admin_pw),dest='/ingresar')
        self.assertFalse((self.dir/'activation.txt').exists())
        self.req(staff,'/inicializar',status=404)
        self.post(staff,'/ingresar',dict(email=ADMIN,password=admin_pw),dest='/verificar')
        otp=self.capture(ADMIN,r'\b(\d{8})\b')
        self.req(staff,'/admin/usuarios',status=303,dest='/ingresar')
        self.post(staff,'/verificar',dict(code='00000000'),422)
        self.post(staff,'/verificar',dict(code=otp),dest='/admin')
        self.req(staff,'/admin',status=303,dest='/admin/datos')
        self.req(staff,'/admin/datos')
        users='/admin/usuarios'
        invitation=dict(action='create',name='Portal de prueba',email=CLIENT,role='cliente',confirm_mail=1)
        self.req(staff,users,invitation,403)
        self.post(staff,users,dict(invitation,role='editor'),200)
        self.post(staff,users,dict(invitation,confirm_mail=''),200)
        self.post(staff,users,dict(action='disable',user_id=1),200)
        self.assertFalse(self.mail.exists())
        self.post(staff,users,invitation,dest=users)
        code=self.capture(CLIENT,r'\b([0-9a-f]{48})\b')
        screen=self.req(staff,users)
        self.assertIn(CLIENT,screen)
        self.assertNotIn(code,screen)
        pw=secrets.token_hex(16)
        params=dict(email=CLIENT,code=code,password='00000000',newpassword=pw,repeat=pw)
        self.post(person,'/ingresar',dict(email=CLIENT,password=params['password']),422)
        self.post(person,'/activar',dict(params,newpassword=''),422)
        self.post(person,'/activar',params,dest='/ingresar')
        self.post(person,'/activar',params,422)
        self.post(person,'/ingresar',dict(email=CLIENT,password=params['password']),422)
        def login_person():
            self.post(person,'/ingresar',dict(email=CLIENT,password=pw),dest='/entregas')
        login_person()
        self.assertIn('no tiene proyectos',self.req(person,'/entregas'))
        self.req(person,users,status=403)
        self.req(person,'/entregas?csv=1',status=403)
        self.sql("""
         $db->exec("INSERT INTO clients(name) VALUES ('Empresa de ensayo');
            INSERT INTO projects(name,client_id) VALUES ('Frente de ensayo',1);
            INSERT INTO batches(project_id,file_hash,status,row_count,volume) VALUES(1,REPEAT('f',64),'published',1,110.401);
            INSERT INTO deliveries(project_id,batch_id,source_ref,delivered_on,delivered_time,destination,gallons,remision,receipt)
            VALUES(1,1,'ejemplo','2026-01-10','09:00:00','EQ42',110.401,'12345','12345')");
        """)
        self.post(staff,'/admin/datos',dict(action='grant',user_id=2,project_id=1,permission='read'))
        self.req(person,'/entregas',status=303,dest='/ingresar')
        login_person()
        self.assertIn('EQ42',self.req(person,'/entregas'))
        self.req(person,'/entregas?csv=1',status=403)
        self.post(staff,users,dict(action='revoke',user_id=2),dest=users)
        self.req(person,'/entregas',status=303,dest='/ingresar')
        login_person()
        self.post(staff,users,dict(action='disable',user_id=2),dest=users)
        self.req(person,'/entregas',status=303,dest='/ingresar')
        self.post(person,'/ingresar',dict(email=CLIENT,password=pw),422)
        self.post(staff,users,dict(action='enable',user_id=2),dest=users)
        login_person()
        (self.dir/'rechazar').touch()
        renew=dict(action='renew',user_id=2,confirm_mail=1)
        self.post(staff,users,renew,dest=users)
        self.assertIn('Falló el envío',self.req(staff,users))
        self.req(person,'/entregas',status=303,dest='/ingresar')
        self.assertFalse(self.mail.exists())
        (self.dir/'rechazar').unlink()
        self.post(staff,users,renew,dest=users)
        newcode=self.capture(CLIENT,r'\b([0-9a-f]{48})\b')
        self.assertTrue(newcode!=code)
        self.post(person,'/activar',params,422)
        self.post(person,'/activar',dict(params,code=newcode),dest='/ingresar')
        login_person()
        audit=self.req(staff,'/admin/actividad')
        for word in ['usuarios.alta','usuarios.correo_fallido','usuarios.cerrar_sesiones','cuenta.activar']:
            self.assertIn(word,audit)
        for secret in [otp,code,newcode,pw,admin_pw]:
            self.assertTrue(secret not in audit)
        self.post(staff,'/admin/datos',dict(action='revoke',user_id=2,project_id=1))
        self.req(person,'/entregas',status=303,dest='/ingresar')
        login_person()
        self.assertIn('no tiene proyectos',self.req(person,'/entregas'))
        self.assertFalse(self.mail.exists())


if __name__=='__main__':
    unittest.main()
