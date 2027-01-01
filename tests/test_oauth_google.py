"""Circuito OAuth de C.I. Centro en PHP y MariaDB locales con Google simulado.

Usa CI_QA_MYSQL_PORT de una instancia de ensayo. La copia temporal del sitio
captura los correos de acceso, sustituye ambos transportes de Google y solo
recibe tráfico en 127.0.0.1. El cliente de la prueba no sigue redirecciones.
"""
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import unittest
from urllib import error, parse, request

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_inteligencia as ic

OWNER = 'analistadata@cicentro.com.co'
PANEL = ic.PANEL + '?vista=visibilidad'
CALLBACK = ic.PANEL + '/google/retorno'
AUTH = 'https://accounts.google.com/o/oauth2/v2/auth'
SCOPE = 'https://www.googleapis.com/auth/webmasters.readonly'
CLIENT = '123456789012-' + 'a' * 32 + '.apps.googleusercontent.com'
SECRET = 'GOCSPX-' + secrets.token_urlsafe(21)
WEB = dict(client_id=CLIENT, client_secret=SECRET, project_id='ci-centro-visibilidad',
           redirect_uris=[ic.ORIGIN + CALLBACK], auth_uri='https://accounts.google.com/o/oauth2/auth',
           token_uri='https://oauth2.googleapis.com/token')
CODE = '4/qa-codigo-ficticio-0123456789-abcdef'

# Emula cada respuesta en la frontera del transporte. La petición de canje
# debe corresponder al desafío PKCE que recibió el navegador en ese intento.
OAUTH = r"""
function gsc_oauth_http(string $op,array $fields=[],string $bearer=''):array {
    $root=dirname(__DIR__);
    $mode=file_get_contents($root.'/mode');
    $step=$op==='token' ? $fields['grant_type'] : $op;
    file_put_contents($root.'/events',$step."\n",FILE_APPEND);
    $access='token-ficticio-de-acceso-1234567890';
    $refresh='token-ficticio-renovable-1234567890';
    if ($op==='token') {
        if ($fields['client_id']!=='__CLIENT__' || $fields['client_secret']!=='__SECRET__')
            throw new LogicException('El cliente de prueba no coincide.');
        $out=['access_token'=>$access,'expires_in'=>3600,'token_type'=>'Bearer'];
        if ($step==='authorization_code') {
            $pkce=rtrim(strtr(base64_encode(hash('sha256',$fields['code_verifier'],true)),'+/','-_'),'=');
            if (!hash_equals(file_get_contents($root.'/challenge'),$pkce) ||
                $fields['redirect_uri']!=='__REDIRECT__' || $fields['code']!=='__CODE__')
                throw new LogicException('El canje no corresponde al inicio de sesión.');
            $out['scope']=GSC_SCOPE.($mode==='extra'?' https://www.googleapis.com/auth/drive':'');
            if ($mode!=='short') $out['refresh_token']=$refresh;
        } elseif ($step==='refresh_token') {
            if ($fields['refresh_token']!==$refresh) throw new LogicException('Se esperaba la sesión guardada.');
            if ($mode==='revoked') throw new DomainException('invalid_grant');
            if ($mode==='timeout') throw new DomainException('Error transitorio de prueba.');
            if ($mode==='much_scope') $out['scope']=GSC_SCOPE.' https://www.googleapis.com/auth/drive';
        } else throw new LogicException('Canje inesperado.');
        return $out;
    }
    if ($op==='site' && $bearer===$access) {
        return ['siteUrl'=>$mode==='wrong'?'https://ejemplo.invalid/':GSC_SITE,
                'permissionLevel'=>$mode==='unverified'?'siteUnverifiedUser':'siteOwner'];
    }
    if ($op==='revoke' && in_array($fields['token']??'',[$access,$refresh],true)) {
        if ($mode==='timeout') throw new DomainException('Error transitorio de prueba.');
        return [];
    }
    throw new LogicException('Operación OAuth inesperada.');
}
"""
REPORT = r"""
function gsc_http(string $resource,string $token,?string $data):array {
    if ($token!=='token-ficticio-de-acceso-1234567890') throw new LogicException('Acceso inesperado.');
    file_put_contents(dirname(__DIR__).'/events',$resource."\n",FILE_APPEND);
    return match ($resource) {
        'query'=>['rows'=>[],'responseAggregationType'=>'byProperty'],
        'sitemap'=>['contents'=>[['type'=>'web','submitted'=>42]]],
        'inspect'=>['inspectionResult'=>['indexStatusResult'=>['verdict'=>'PASS','coverageState'=>'Indexada']]],
        default=>throw new LogicException('Informe inesperado.')
    };
}
"""


@unittest.skipUnless(ic.base.PORT, 'Configura CI_QA_MYSQL_PORT de ensayo local')
class GoogleOAuth(unittest.TestCase):
    req, post, capture = ic.Inteligencia.req, ic.Inteligencia.post, ic.Inteligencia.capture

    @classmethod
    def setUpClass(cls):
        ic.Inteligencia.setUpClass.__func__(cls)
        # El usuario con permiso especial solo se registra en la base efímera.
        cls.sql(f"""$db->exec("INSERT INTO users (name,email,role,password_hash)
            SELECT 'Responsable local','{OWNER}',role,password_hash FROM users WHERE email='admin@example.invalid'");
            $db->exec("CREATE TABLE oauth_initial LIKE ic_oauth");
            $db->exec("INSERT INTO oauth_initial SELECT * FROM ic_oauth");""")
        stub=(OAUTH.replace('__CLIENT__',CLIENT).replace('__SECRET__',SECRET)
              .replace('__REDIRECT__',ic.ORIGIN+CALLBACK).replace('__CODE__',CODE))
        for file,fn,mock in [('gsc_oauth','gsc_oauth_http',stub),('search_console','gsc_http',REPORT)]:
            path=cls.dir/'app'/(file+'.php')
            source,n=re.subn(r'function\s+'+fn+r'\(', 'function disabled_'+fn+'(', path.read_text())
            if n!=1: raise RuntimeError('No se aisló el transporte de '+file)
            path.write_text(source+'\n'+mock+'\n')

    def setUp(self):
        self.sql("""$db->exec("DELETE FROM ic_oauth");
                    $db->exec("INSERT INTO ic_oauth SELECT * FROM oauth_initial");
                    $db->exec("DELETE FROM access_rates");""")
        self.events=self.dir/'events'
        self.events.write_text('')
        self.mode=self.dir/'mode'
        self.mode.write_text('ok')
        self.owner=self.login(OWNER)

    def login(self,email):
        if email not in self.sessions:
            client=ic.base.client()
            self.post(client,'/ingresar',dict(email=email,password=self.password),dest='/verificar')
            code=self.capture(email,r'\b(\d{8})\b')
            self.post(client,'/verificar',dict(code=code),dest='/admin')
            self.sessions[email]=client
        return self.sessions[email]

    def state(self):
        out=subprocess.check_output(['php','-r',"""
            require 'app/db.php'; require 'app/search_console.php';
            echo gsc_status()['oauth']['state'];
        """],env=self.env,cwd=self.dir,text=True)
        return out.strip()

    def send(self,path=PANEL,fields=None,document=None,client=None,expected=(303,)):
        c=client or self.owner
        self.assertTrue(path.startswith(ic.PANEL))
        headers={}
        data=None
        if fields is not None:
            form=dict(fields)
            if '_csrf' not in form:
                form['_csrf']=ic.base.AccessForm(self.req(c,PANEL)).fields['_csrf']['value']
            if document is None:
                data=parse.urlencode(form).encode()
            else:
                boundary='---oauthPrueba'+secrets.token_hex(8)
                headers['Content-Type']='multipart/form-data; boundary='+boundary
                items=[f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
                       for k,v in form.items()]
                items.append(f'--{boundary}\r\nContent-Disposition: form-data; name="cliente"; filename="web.json"\r\n'
                             f'Content-Type: application/json\r\n\r\n{json.dumps(document)}\r\n--{boundary}--\r\n')
                data=''.join(items).encode()
        try:
            response=c.open(request.Request(self.origin+path,data=data,headers=headers),timeout=15)
        except error.HTTPError as exc:
            response=exc
        with response:
            html=response.read().decode()
            self.assertIn(response.status,expected)
            if path.startswith(CALLBACK) or (fields and fields.get('accion')=='oauth_conectar' and response.status==200):
                self.assertEqual(response.headers['Referrer-Policy'],'no-referrer')
                self.assertIn('no-store',response.headers['Cache-Control'])
            if response.status==303:
                target=response.headers['Location']
                self.assertIn(parse.urlsplit(target).path,(ic.PANEL,'/ingresar'))
                self.assertFalse(parse.urlsplit(target).netloc)
                self.assertFalse({'code','state','error','access_token'}&parse.parse_qs(parse.urlsplit(target).query).keys())
            self.assertNotIn(SECRET,html)
            return html

    def configure(self):
        self.send(fields={'accion':'oauth_cliente'},document={'web':WEB})
        self.assertEqual(self.state(),'ready')
        self.assertIn('Conectar con Google',self.req(self.owner,PANEL))

    def start_oauth(self):
        page=self.send(fields={'accion':'oauth_conectar'},expected=(200,))
        links=ic.base.AccessForm(page).links
        [uri]=[url for url in links if url.startswith(AUTH+'?')]
        values=parse.parse_qs(parse.urlsplit(uri).query,strict_parsing=True)
        for field,expected in {'scope':SCOPE,'access_type':'offline','client_id':CLIENT,'response_type':'code',
                               'code_challenge_method':'S256','redirect_uri':ic.ORIGIN+CALLBACK}.items():
            self.assertEqual(values[field],[expected])
        self.assertNotIn('code_verifier',values)
        self.assertEqual(values['include_granted_scopes'],['false'])
        self.assertEqual(values['login_hint'],[OWNER])
        self.assertIn('consent',values['prompt'][0].split())
        self.assertIn('http-equiv="refresh"',page)
        self.assertGreaterEqual(len(values['state'][0]),32)
        (self.dir/'challenge').write_text(values['code_challenge'][0])
        return values['state'][0]

    def finish(self,state,**extras):
        params={'state':state,**(extras or {'code':CODE})}
        self.send(path=CALLBACK+'?'+parse.urlencode(params))

    def connect(self):
        self.configure()
        self.finish(self.start_oauth())
        self.assertEqual(self.state(),'connected')

    def cron(self):
        return subprocess.run(['php','-f','app/ic_diario.php'],cwd=self.dir,env=self.env,
                              capture_output=True,text=True)

    def test_permisos_de_administracion_y_csrf(self):
        anonymous=ic.base.client()
        self.req(anonymous,PANEL,status=303,dest='/ingresar')
        other=self.login(ic.base.ADMIN)
        for action in ('oauth_cliente','oauth_conectar','oauth_desconectar','oauth_retirar'):
            with self.subTest(action=action):
                self.send(fields={'accion':action,'_csrf':''},expected=(403,))
                self.send(client=other,fields={'accion':action},expected=(403,))
        self.assertEqual(self.state(),'missing')
        self.assertFalse(self.events.read_text())
        self.assertNotIn('name="cliente"',self.req(other,PANEL))
        self.assertIn('name="cliente"',self.req(self.owner,PANEL))

    def test_migracion_desde_panel_anterior(self):
        # Solo en la instancia temporal identificada por access.py.
        self.sql("""$db->exec('DROP TABLE ic_oauth');
                    $db->exec('UPDATE ic_control SET version_no=2');""")
        self.assertEqual(self.cron().returncode,0)
        self.assertEqual(self.cron().returncode,0)
        self.assertEqual(self.state(),'missing')
        self.assertIn(ic.TERM,self.req(self.owner,ic.Inteligencia.url(self,'visibilidad')))
        self.assertIn('name="cliente"',self.req(self.owner,PANEL))
        self.assertEqual(self.sql("echo $db->query('SELECT version_no FROM ic_control')->fetchColumn();").strip(),'3')

    @unittest.skipUnless(os.getenv('CI_QA_CHROMIUM'),'Navegador local opcional')
    def test_navegador_desde_archivo_hasta_sincronizacion(self):
        from playwright.sync_api import sync_playwright
        cookies=[dict(name=c.name,value=c.value,url=self.origin) for h in self.owner.handlers
                 if hasattr(h,'cookiejar') for c in h.cookiejar]
        steps=[]
        def local_only(route):
            url=route.request.url
            if url.startswith(self.origin+'/'):
                return route.continue_()
            if url.startswith(AUTH+'?'):
                params=parse.parse_qs(parse.urlsplit(url).query)
                (self.dir/'challenge').write_text(params['code_challenge'][0])
                steps.append(params['scope'][0])
                target=self.origin+CALLBACK+'?'+parse.urlencode({'code':CODE,'state':params['state'][0]})
                return route.fulfill(body='<a href="'+target.replace('&','&amp;')+'">Confirmar lectura simulada</a>',
                                     content_type='text/html')
            return route.abort()
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['CI_QA_CHROMIUM'])
            page=browser.new_page(service_workers='block',viewport={'width':390,'height':850})
            page.context.add_cookies(cookies)
            page.route('**/*',local_only)
            page.set_default_timeout(12000)
            page.goto(self.origin+PANEL)
            page.locator('input[name=cliente]').set_input_files(dict(name='client_secret_demo.json',
                mimeType='application/json',buffer=json.dumps({'web':WEB}).encode()))
            page.get_by_role('button',name='Guardar cliente').click()
            page.get_by_role('button',name='Conectar con Google').click()
            page.get_by_text('Confirmar lectura simulada').click()
            page.get_by_text('Google confirmó acceso',exact=False).wait_for()
            self.assertNotIn('code=',page.url)
            self.assertEqual(self.state(),'connected')
            self.assertEqual(steps,[SCOPE])
            page.get_by_role('button',name='Sincronizar ahora').click()
            page.get_by_text('Google aún no tiene datos de rendimiento',exact=False).first.wait_for()
            self.assertIn('query',self.events.read_text())
            browser.close()

    def test_rechaza_cliente_incorrecto(self):
        for doc in [{'type':'service_account'},{'installed':WEB},{'web':dict(WEB,project_id='otra-cuenta')},
                    {'web':dict(WEB,redirect_uris=['https://ejemplo.invalid'+CALLBACK])},
                    {'web':dict(WEB,redirect_uris=[ic.ORIGIN+CALLBACK,'https://ejemplo.invalid/'])},
                    {'web':dict(WEB,exceso='a'*32768)}]:
            with self.subTest(kind=list(doc)):
                self.sql('$db->exec("DELETE FROM access_rates");')
                self.send(fields={'accion':'oauth_cliente'},document=doc,expected=(422,))
                self.assertEqual(self.state(),'missing')
        self.assertFalse(self.events.read_text())

    def test_cancelacion_y_estado_invalido(self):
        self.configure()
        state=self.start_oauth()
        self.finish(state,error='access_denied',error_description='TextoAjenoQA')
        self.assertNotIn('TextoAjenoQA',self.req(self.owner,PANEL))
        self.finish(state)
        self.finish('x'*64)
        self.assertEqual(self.state(),'ready')
        self.assertFalse(self.events.read_text())

    def test_estado_aislado_y_de_un_solo_uso(self):
        self.configure()
        old=self.start_oauth()
        current=self.start_oauth()
        self.assertNotEqual(old,current)
        self.finish(old)
        self.finish(current,code=CODE,iss='https://ejemplo.invalid')
        self.finish(current)
        self.assertEqual(self.state(),'ready')
        self.assertFalse(self.events.read_text())

    def test_rechaza_scope_extra_propiedad_distinta_o_permiso_invalido(self):
        self.configure()
        for reason in ('extra','wrong','unverified','short'):
            with self.subTest(reason=reason):
                self.mode.write_text(reason)
                self.events.write_text('')
                self.sql('$db->exec("DELETE FROM access_rates");')
                self.finish(self.start_oauth())
                self.assertEqual(self.state(),'ready')
                self.assertIn('authorization_code',self.events.read_text())
                if reason in ('wrong','unverified'):
                    self.assertIn('site',self.events.read_text())

    def test_conexion_cifrado_renovacion_y_desconexion(self):
        self.configure()
        state=self.start_oauth()
        self.finish(state)
        self.assertEqual(self.state(),'connected')
        log=self.events.read_text()
        self.assertIn('authorization_code',log)
        self.assertIn('site',log)
        self.finish(state)
        self.assertEqual(self.events.read_text(),log)
        result=self.cron()
        self.assertEqual(result.returncode,0,result.stderr)
        for op in ('refresh_token','query','sitemap','inspect'):
            self.assertIn(op,self.events.read_text().splitlines())
        page=self.req(self.owner,PANEL)
        stored=bytes.fromhex(self.sql("""foreach (['ic_oauth','audit_events'] as $tab)
            foreach ($db->query('SELECT * FROM '.$tab)->fetchAll(PDO::FETCH_ASSOC) as $row)
                echo bin2hex(implode(',',array_map('strval',$row)));""")).decode('latin-1')
        for val in [SECRET,'token-ficticio-renovable','token-ficticio-de-acceso',CODE]:
            self.assertNotIn(val,stored+page+result.stdout+result.stderr)
        self.assertIn('Desconectar Google',page)
        self.send(fields={'accion':'oauth_desconectar'},expected=(422,))
        self.assertEqual(self.state(),'connected')
        self.send(fields={'accion':'oauth_desconectar','confirmar':'1'})
        self.assertIn('revoke',self.events.read_text().splitlines())
        self.assertEqual(self.state(),'ready')
        self.send(fields={'accion':'oauth_retirar'},expected=(422,))
        self.send(fields={'accion':'oauth_retirar','confirmar':'1'})
        self.assertEqual(self.state(),'missing')
        self.assertIn(ic.TERM,self.req(self.owner,ic.Inteligencia.url(self,'visibilidad')))

    def test_desconexion_sin_respuesta_de_google(self):
        self.connect()
        self.mode.write_text('timeout')
        self.events.write_text('')
        self.send(fields={'accion':'oauth_desconectar','confirmar':'1'})
        self.assertIn('revocación remota',self.req(self.owner,PANEL))
        self.assertEqual(self.state(),'ready')
        self.assertEqual(self.cron().returncode,0)
        self.assertEqual(self.events.read_text().splitlines(),['revoke'])

    def test_fallo_transitorio_no_descarta_el_permiso(self):
        self.connect()
        self.mode.write_text('timeout')
        self.assertNotEqual(self.cron().returncode,0)
        self.assertEqual(self.state(),'connected')
        self.mode.write_text('ok')
        self.assertEqual(self.cron().returncode,0)
        self.assertEqual(self.state(),'connected')

    def test_renovacion_con_mas_permisos_detiene_la_carga(self):
        self.connect()
        self.mode.write_text('much_scope')
        self.events.write_text('')
        self.assertNotEqual(self.cron().returncode,0)
        self.assertEqual(self.state(),'revoked')
        self.assertNotIn('query',self.events.read_text())

    def test_revocacion_de_google_conserva_informes(self):
        self.connect()
        self.mode.write_text('revoked')
        self.events.write_text('')
        result=self.cron()
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(self.state(),'revoked')
        self.assertIn('refresh_token',self.events.read_text())
        self.assertNotIn('query',self.events.read_text())
        self.assertIn(ic.TERM,self.req(self.owner,ic.Inteligencia.url(self,'visibilidad')))


if __name__=='__main__':
    unittest.main()
