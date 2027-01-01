"""No se conecta al exterior. Autenticación y correo de aviso con archivos capturados."""
import unittest,secrets,subprocess
from unittest.mock import patch
import access as base
class Delivery(unittest.TestCase):
    def test_route(self):
        import json
        for origin in ('https://cicentro.com.co','https://portalci.rayogestion.com'):
            for old in ([],['anterior@example.invalid']):
                result=subprocess.check_output(['php','-r',"""require 'notificar.php';
                    echo json_encode(leads_delivery(json_decode($argv[1],true)));""",
                    json.dumps(dict(origin=origin,notify=old))],cwd=base.ROOT,text=True)
                self.assertEqual(json.loads(result),['https://cicentro.com.co','lidercomercial@cicentro.com.co'])

class Leads(base.Access):
    test_access=None
    def setUp(self):
        cfg=base.CONFIG.replace("'app'=>'pulso'","'app'=>'site','pqr'=>'https://ejemplo.invalid/pqr','notify'=>['ventas@example.invalid']")
        with patch.object(base,'CONFIG',cfg):
            super().setUp()
        for name in ['cms','leads']:self.sql('$db->exec(file_get_contents("app/'+name+'.sql"));')
        self.ref='CI-'+secrets.token_hex(8).upper()
        self.url='/admin/solicitudes?ref='+self.ref
        self.sql("""$db->exec("INSERT INTO leads(reference,token,payload,created_at,updated_at,next_notice) VALUES ('"""+self.ref+"""',UUID(),'{}',UTC_TIMESTAMP(),UTC_TIMESTAMP(),UTC_TIMESTAMP())");""")
        self.pw=secrets.token_hex(16)
        self.email='ventas@example.invalid'
        self.sql("""$q=$db->prepare("INSERT INTO users(name,email,role,password_hash) VALUES(?,?,?,?)");
        $q->execute(['Ventas','ventas@example.invalid','comercial',password_hash('"""+self.pw+"""',PASSWORD_DEFAULT)]);
        $q->execute(['Edicion','editor@example.invalid','editor',password_hash('"""+self.pw+"""',PASSWORD_DEFAULT)]);
        $q->execute(['Admin','admin@example.invalid','admin',password_hash('"""+self.pw+"""',PASSWORD_DEFAULT)]);""")
    def login(self,c,email,dest):
        form=self.req(c,'/ingresar')
        self.assertIn('mailto:lidercomercial@cicentro.com.co',form)
        self.assertNotIn('liderlogistica@',form)
        self.post(c,'/ingresar',{'email':email,'password':self.pw},dest='/verificar')
        self.assertIn('Panel web de C.I. Centro',self.mail.read_text())
        code=self.capture(email,r'\b(\d{8})\b')
        self.post(c,'/verificar',{'code':code},dest=dest)
    def test_panel_completo(self):
        # Ruta efectiva del panel con sesión, segundo factor y correo capturado.
        import sys
        subprocess.run([sys.executable,'-B',str(base.ROOT.parent/'build.py'),'--live',
                        '--out',str(self.dir/'app/pages')],check=True)
        c=base.client()
        news='/admin/noticias'
        stats='/admin/analitica'
        self.req(c,news,status=303,dest='/ingresar')
        self.login(c,base.ADMIN,'/admin')
        self.req(c,'/admin',status=303,dest='/admin/contenido')
        html=self.req(c,'/admin/contenido')
        for url in [news,stats,'/admin/solicitudes']:
            self.assertIn('href="'+url+'"',html)
        for url,data in [(news,dict(action='prepare')),(stats,dict(accion='instalar'))]:
            self.req(c,url,data,status=403)
            self.post(c,url,data,dest=url)
        self.assertIn('Sección de noticias · Apagada',self.req(c,news))
        self.assertIn('Activar con consentimiento',self.req(c,stats))
        a=base.client()
        self.req(a,'/noticias/',status=404)
        self.req(a,'/api/analitica/informe',status=404)
        self.assertNotIn('analitica.js',self.req(a,'/'))
        self.login(a,self.email,'/admin')
        for url in (news,stats):
            self.req(a,url,status=403)
    def test_destination(self):
        c=base.client()
        self.req(c,self.url,status=303,dest='/ingresar')
        self.post(c,'/ingresar',dict(email=self.email,password='invalid'),422)
        self.login(c,self.email,self.url)
        self.assertIn(self.ref,self.req(c,self.url))
        c=base.client()
        self.req(c,self.url,status=303,dest='/ingresar')
        self.login(c,base.ADMIN,self.url)
        self.assertIn(self.ref,self.req(c,self.url))
    def test_denied_role(self):
        c=base.client()
        self.req(c,self.url,status=303,dest='/ingresar')
        self.login(c,'editor@example.invalid','/admin')
        self.req(c,self.url,status=403)
    def test_invalid(self):
        c=base.client()
        self.req(c,'/admin/solicitudes?ref=otra&next=/externo',status=303,dest='/ingresar')
        self.login(c,self.email,'/admin')
    def test_cron(self):
        stub=self.dir/'capturar'
        for attempt in range(2):
            run=subprocess.run(['php','-d','sendmail_path='+str(stub),'aviso.php'],cwd=self.dir/'app',env=self.env,capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            if attempt==0:
                body=self.mail.read_text().split('Abre el enlace')[0]
                self.assertIn('recibió la solicitud de cotización '+self.ref,body)
                self.assertIn('https://ejemplo.invalid'+self.url,self.mail.read_text())
                self.mail.unlink()
            else:self.assertFalse(self.mail.exists())
if __name__=='__main__':unittest.main()
