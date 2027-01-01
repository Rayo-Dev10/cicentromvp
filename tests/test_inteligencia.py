"""Inteligencia comercial, extremo a extremo en bucle local con datos ficticios.

Usa el enrutador de producción y su doble factor con el buzón capturado de access.
No llama a Google ni requiere credenciales del sitio. CI_QA_MYSQL_PORT es un
puerto de MariaDB/MySQL de ensayo, siempre en 127.0.0.1.
"""
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch
from urllib import request
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import access as base

PANEL = '/admin/inteligencia'
ORIGIN = 'https://cicentro.com.co'
VIEWS = ('visibilidad', 'demanda', 'comportamiento', 'conversion', 'seo', 'acciones', 'ia', 'salud')
TERM = 'proveedor de acpm para obra'
WIN = 'CI-AAAAAAAAAAAAAAA1'

def metric(keys, clicks, impressions, position):
    return dict(keys=keys,clicks=clicks,impressions=impressions,position=position)

def report(end, prior=False):
    start=end-timedelta(days=6)
    days=[metric([str(start+timedelta(days=i))],12+i,300+10*i,6.7)
          for i in range(7)]
    terms=[
        (TERM, '/soluciones/acpm-a-boca-de-maquina/', 19 if prior else 4, 450, 8.2),
        ('instalación de paneles solares industriales','/soluciones/paneles-solares/',9,530,10.5),
        ('suministro de lubricantes en caldas','/soluciones/lubricantes/',13,180,6.4),
        ('c.i. centro combustibles','/',50,80,1.7),
        ('comprar urea para flota','/soluciones/urea/',5,170,15.4),
    ]
    return dict(start=str(start),end=str(end),days=days,
        queries=[metric([t],*rest) for t,p,*rest in terms],
        pages=[metric([ORIGIN+p],*rest) for t,p,*rest in terms],
        pairs=[metric([t,ORIGIN+p],*rest) for t,p,*rest in terms])


@unittest.skipUnless(base.PORT, 'Configura CI_QA_MYSQL_PORT de ensayo local')
class Inteligencia(unittest.TestCase):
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
        cls.env,cls.sql,cls.log=fixture.env,staticmethod(fixture.sql),fixture.log
        app=cls.dir/'app'
        shutil.copy2(app/'migrations/lead_attribution.sql',app)
        subprocess.run([sys.executable,'-B',str(base.ROOT.parent/'build.py'),'--live',
                        '--host',ORIGIN,'--out',str(app/'pages')],check=True,stdout=subprocess.DEVNULL)
        shutil.move(app/'pages/assets',cls.dir/'web/assets')
        for file in ('console.css','inteligencia.css','analitica.css'):
            shutil.copy2(app/file,cls.dir/'web/assets'/file)
        for module in ('cms','leads','noticias'):
            cls.sql('$db->exec(file_get_contents("app/'+module+'.sql"));')
        cls.password=secrets.token_hex(18)
        cls.sessions={}
        cls.sql("""
        $q=$db->prepare('INSERT INTO users(name,email,role,password_hash) VALUES(?,?,?,?)');
        foreach(['admin','comercial','editor'] as $role)
            $q->execute(['Ensayo',$role.'@example.invalid',$role,password_hash('"""+cls.password+"""',PASSWORD_DEFAULT)]);
        """)
        today=datetime.now(ZoneInfo('America/Bogota')).date()
        cls.end=today-timedelta(days=today.weekday()+1)
        cls.start=cls.end-timedelta(days=6)
        periods=[report(cls.end),report(cls.start-timedelta(days=1),True)]
        # Se ejecuta dos veces para detectar migraciones no idempotentes.
        code=r"""
        require 'app/db.php';
        require 'app/analitica.php';
        require 'app/inteligencia.php';
        ic_install(); ic_install();
        $periods=json_decode(stream_get_contents(STDIN),true,16,JSON_THROW_ON_ERROR);
        gsc_ingest($periods);
        $day=$periods[0]['start'];
        q('UPDATE web_measurement SET enabled=1,approved_notice=? WHERE id=1',[AN_NOTICE]);
        foreach([['/',122],['/sectores/industria/',84],['/soluciones/paneles-solares/',46],
                 ['/soluciones/urea/',19],['/admin/',95],['/pqr/',57]] as [$route,$n]){
            foreach(['_','boton'] as $zone)
                q('INSERT INTO web_metrics(day_co,route,layout_id,viewport,zone_key,views,actions,active_seconds,s75,repeat_groups)
                    VALUES (?,?,?,?,?,?,?,?,?,?)',[$day,$route,'abcdef012345','m',$zone,$n,$zone==='_'?0:7,$n*24,(int)($n*.7),2]);
        }
        q('INSERT INTO ic_inspection(route,verdict,coverage,checked_at) VALUES (?,?,?,NOW())',
          ['/','PASS','Indexada']);
        foreach(['ganada','propuesta','en_gestion','recibida','ganada','viabilidad','descartada'] as $i=>$stage){
            $ref='CI-AAAAAAAAAAAAAAA'.($i+1);
            $payload=['linea'=>['acpm','solar','lubricantes'][$i%3],
                      'sector'=>['industria','obra-civil','mineria'][$i%3],
                      'nombre'=>'NoMostrarNombreQA','email'=>'no-mostrar@example.invalid'];
            q('INSERT INTO leads(reference,token,payload,stage,created_at,updated_at) VALUES(?,UUID(),?,?,?,UTC_TIMESTAMP())',
              [$ref,json_encode($payload),$stage,$day.' 17:00:00']);
            if ($i<5) q('INSERT INTO lead_attribution(reference,source,landing,notice_version,created_at) VALUES(?,?,?,?,UTC_TIMESTAMP())',
                [$ref,['google','ia','redes','referido','google_maps'][$i],'/sectores/industria/',LEADS_CHANNEL_NOTICE]);
        }
        ic_valor_guardar($db,'CI-AAAAAAAAAAAAAAA5',12650000,0);
        """
        subprocess.run(['php','-r',code],cwd=cls.dir,env=cls.env,input=json.dumps(periods),text=True,check=True)

    def login(self,role='admin'):
        # Una sesión por rol durante la prueba respeta el límite de OTP.
        if role in self.sessions:
            return self.sessions[role]
        c=base.client()
        email=role+'@example.invalid'
        self.post(c,'/ingresar',dict(email=email,password=self.password),dest='/verificar')
        code=self.capture(email,r'\b(\d{8})\b')
        self.post(c,'/verificar',dict(code=code),dest='/admin')
        self.sessions[role]=c
        return c

    def url(self,view):
        return f'{PANEL}?vista={view}&desde={self.start}&hasta={self.end}'

    def test_retorno_controlado_tras_doble_factor(self):
        c=base.client()
        self.req(c,PANEL+'?vista=visibilidad&next=https://ejemplo.invalid/',status=303,dest='/ingresar')
        email='admin@example.invalid'
        self.post(c,'/ingresar',dict(email=email,password=self.password),dest='/verificar')
        code=self.capture(email,r'\b(\d{8})\b')
        self.post(c,'/verificar',dict(code=code),dest=PANEL+'?vista=visibilidad')

    def test_proceso_diario_sin_credencial_y_mapa(self):
        status=subprocess.check_output(['php','-f','app/ic_diario.php','--','estado'],cwd=self.dir,env=self.env,text=True)
        self.assertIn('Mapa agregado activo',status)
        self.assertIn('Credencial de Google pendiente',status)
        subprocess.run(['php','-f','app/ic_diario.php'],cwd=self.dir,env=self.env,check=True)
        self.assertTrue(self.sql("echo (int)$db->query('SELECT last_job IS NOT NULL FROM ic_control')->fetchColumn();").strip()=='1')

    def test_acceso(self):
        self.req(base.client(),PANEL,status=303,dest='/ingresar')
        for role in ('comercial','editor'):
            self.req(self.login(role),PANEL,status=403)
        self.req(self.login(),PANEL,{'accion':'decision'},403)

    def test_ocho_vistas(self):
        c=self.login()
        self.assertIn('href="'+PANEL+'"',self.req(c,'/admin/contenido'))
        expected={
            'visibilidad':[TERM,'2.310','Indexación del sitio','Google Search Console'],
            'demanda':['Energía solar','Industria','Suministro de ACPM'],
            'comportamiento':['/sectores/industria/','/soluciones/paneles-solares/','252'],
            'conversion':['5 de 7','Búsqueda de Google','Sin atribución',WIN],
            'seo':['Compra probable',TERM,'Caída de clics','CTR bajo'],
            'acciones':['Recomendaciones'], 'ia':['Visibilidad IA','Copilot'],
            'salud':['Salud de indexación','IndexNow']
        }
        for view in VIEWS:
            with self.subTest(view=view):
                html=self.req(c,self.url(view))
                self.assertIn('Inteligencia comercial',html)
                self.assertIn('noindex',html)
                for route in VIEWS:
                    self.assertIn('vista='+route,html)
                for text in expected[view]:
                    self.assertIn(text,html)
                self.assertNotIn('NoMostrarNombreQA',html)
                self.assertNotIn('no-mostrar@example.invalid',html)
                if view=='comportamiento':
                    self.assertNotIn('/soluciones/urea/',html)
                    self.assertNotIn('/pqr/',html)

    def test_valor_ganado(self):
        c=self.login()
        url=self.url('conversion')
        fields=dict(accion='valor',referencia=WIN,revision='0',pesos='2500000')
        self.post(c,url,fields)
        self.assertIn('15.150.000',self.req(c,url))
        self.post(c,url,dict(fields,pesos='2000000'),status=422)
        self.post(c,url,dict(fields,referencia='CI-AAAAAAAAAAAAAAA2'),status=422)
        self.post(c,url,dict(fields,accion='retirar',revision='1'))
        self.assertIn('12.650.000',self.req(c,url))

    def test_revision_humana(self):
        c=self.login()
        url=self.url('acciones')
        html=self.req(c,url)
        self.assertIn(TERM,html)
        item=re.search(r'name="idea" value="([0-9a-f]{32})"',html)
        self.assertIsNotNone(item)
        public=self.req(c,'/')
        fields=dict(accion='decision',idea=item[1],revision='0',estado='hecha')
        self.post(c,url,fields,status=422)
        self.post(c,url,dict(fields,estado='aprobada'),dest=url)
        html=self.req(c,url)
        self.assertIn('Historial de decisiones',html)
        self.assertIn('Aprobada',html)
        self.post(c,url,dict(fields,estado='omitida'),status=422)
        self.post(c,url,dict(fields,revision='1'),dest=url)
        self.assertIn('Aplicada',self.req(c,url))
        self.assertEqual(public,self.req(c,'/'))

    def test_importar_fechas(self):
        c=self.login()
        url=self.url('visibilidad')
        token=base.AccessForm(self.req(c,url)).fields['_csrf']['value']
        day=str(self.end-timedelta(days=40))
        boundary='---ArchivoPrueba'+secrets.token_hex(10)
        parts=[]
        for k,v in dict(accion='csv',inicio=day,fin=day,_csrf=token).items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n')
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="archivo"; filename="Fechas.csv"\r\n'
                     f'Content-Type: text/csv\r\n\r\nFecha,Clics,Impresiones,CTR,Posición\n{day},63,6300,1%,8.9\n\r\n--{boundary}--\r\n')
        req=request.Request(self.origin+url,data=''.join(parts).encode(),
                headers={'Content-Type':'multipart/form-data; boundary='+boundary})
        try:
            resp=c.open(req,timeout=15)
        except base.error.HTTPError as e:
            resp=e
        with resp:
            self.assertEqual(resp.status,303)
        html=self.req(c,f'{PANEL}?vista=visibilidad&desde={day}&hasta={day}')
        self.assertIn('6.300',html)
        self.assertNotIn(TERM,html)

    def bing_uploader(self):
        self.sql('$db->exec("DELETE FROM access_rates");')  # Aislar el límite de los lotes en la BD efímera.
        c=self.login()
        def upload(view,kind,csv,status=303):
            url=self.url(view)
            token=base.AccessForm(self.req(c,url)).fields['_csrf']['value']
            boundary='---BingTest'+secrets.token_hex(10)
            parts=[]
            for k,v in dict(accion='bing',tipo=kind,_csrf=token).items():
                parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n')
            for name,body in (csv if isinstance(csv,dict) else {'archivo':csv}).items():
                parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="datos.csv"\r\n'
                             f'Content-Type: text/csv\r\n\r\n{body}\r\n')
            parts.append(f'--{boundary}--\r\n')
            req=request.Request(self.origin+url,data=''.join(parts).encode(),
                    headers={'Content-Type':'multipart/form-data; boundary='+boundary})
            try:
                resp=c.open(req,timeout=15)
            except base.error.HTTPError as e:
                resp=e
            with resp:
                self.assertEqual(resp.status,status)
        return c,upload

    def test_bing(self):
        c,upload=self.bing_uploader()
        upload('ia','pages','URL,Citations\nhttps://cicentro.com.co/,1311')
        upload('ia','prompts','Grounding query;Citations\nMantenimiento para flotas;68')
        upload('salud','index','URL,Estado\n/,Indexada')
        upload('visibilidad','queries','Keywords,Clicks,Impressions,Average Position\nproveedor de equipos para mina,2,180,6.3')
        for text in ('1.311','Mantenimiento para flotas'):
            self.assertIn(text,self.req(c,self.url('ia')))
        for view in ('visibilidad','seo','acciones'):
            self.assertIn('proveedor de equipos para mina',self.req(c,self.url(view)))
        self.assertIn('Indexada</td><td>Indexada',self.req(c,self.url('salud')))
        for bad in ('someone@example.com','=1+2','<script>','3101234567'):
            upload('ia','prompts',f'Consulta,Citas\n{bad},132',422)
        for bad in ('https://example.org/','/admin/','/?id=123','/ruta-privada/'):
            upload('ia','pages',f'URL,Citas\n{bad},14',422)
        upload('ia','pages','URL,Citas\n/,1\n/,2',422)
        upload('ia','index','URL,Estado\n/,Indexada',422)
        self.assertIn('1.311',self.req(c,self.url('ia')))
        upload('ia','pages','URL,Citas\n/,1644')
        result=self.req(c,self.url('ia'))
        self.assertNotIn('1.311',result)
        self.assertIn('1.644',result)
        self.assertIn('Mantenimiento para flotas',result)

    def test_bing_pair(self):
        c,upload=self.bing_uploader()
        upload('ia','pages','URL,Citas\n/,1644')
        pair={'pages':'Cited pages,Citations\n/,4321','prompts':'Grounding query,Citations\n=bad,99'}
        upload('ia','ambas',pair,422)
        self.assertIn('1.644',self.req(c,self.url('ia')))
        pair['prompts']='Grounding query,Citations\nEntrega a maquinaria,7'
        upload('ia','ambas',pair)
        result=self.req(c,self.url('ia'))
        self.assertIn('4.321',result)
        self.assertIn('Entrega a maquinaria',result)
if __name__=='__main__': unittest.main()
