"""Search Console sin red, cuentas reales ni datos de clientes.

Ejecutar con CI_QA_MYSQL_PORT para incluir la persistencia en MariaDB efímera.
Las llamadas a cURL se reemplazan por un adaptador de pruebas solo en el CLI.
"""
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
import unittest

PHP = Path(__file__).resolve().parents[1] / 'production' / 'search_console.php'
PORT = os.getenv('CI_QA_MYSQL_PORT')
SETUP = r"""
require "app/search_console.php";
$cfg=['app'=>'site','origin'=>'https://cicentro.com.co'];
function rejects(callable $test): bool {
    try {$test();} catch(DomainException $e) {return true;}
    return false;
}
function show($d): void {echo json_encode($d,JSON_THROW_ON_ERROR);}
function metric(array $keys, int $c=1, int $i=7, float $p=2.5): array {
    return ['keys'=>$keys,'clicks'=>$c,'impressions'=>$i,'position'=>$p];
}
function sample(string $day='2025-03-14'): array {
    return ['start'=>$day,'end'=>$day,'days'=>[metric([$day])],
        'pairs'=>[metric(['acpm', GSC_SITE.'soluciones/'])],
        'queries'=>[metric(['acpm'])],'pages'=>[metric([GSC_SITE.'soluciones/'])]];
}
"""
DB = r"""
$name=getenv('CI_GSC_DB');
if (!preg_match('/^ci_gsc_[a-f0-9]{16}$/D',$name)) exit(3);
$db=new PDO('mysql:host=127.0.0.1;port='.(int)getenv('CI_QA_MYSQL_PORT').';charset=utf8mb4',
    getenv('CI_QA_MYSQL_USER')?:'root',getenv('CI_QA_MYSQL_PASS')?:'',
    [PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION,PDO::ATTR_DEFAULT_FETCH_MODE=>PDO::FETCH_ASSOC,
     PDO::ATTR_EMULATE_PREPARES=>false]);
$db->exec("SET time_zone='-05:00'");
function q(string $sql,array $values=[]): PDOStatement {
    global $db;$s=$db->prepare($sql);$s->execute($values);return $s;
}
"""
MOCK=r"""
function curl_init($url) {return (object)['url'=>$url,'opts'=>[]];}
function curl_setopt_array($c,$opts) {$c->opts=$opts; return true;}
function curl_setopt($c,$key,$value) {$c->opts[$key]=$value;}
function curl_getinfo($c,$key) {return $GLOBALS['mock_code']??200;}
function curl_exec($c) {
    if ($c->opts[CURLOPT_FOLLOWLOCATION] || !$c->opts[CURLOPT_SSL_VERIFYPEER] ||
        $c->opts[CURLOPT_SSL_VERIFYHOST]!==2) throw new Exception('Protección TLS ausente');
    $body=$c->opts[CURLOPT_POSTFIELDS]??'';
    if ($c->url===GSC_OAUTH) {
        parse_str($body,$fields);
        if (!isset($GLOBALS['mock_code']) && ($fields['grant_type']!=='refresh_token' || isset($fields['assertion']) ||
            $fields['refresh_token']!=='offline-test-local' || $fields['client_secret']!=='secret-test-local'))
            throw new Exception('No se recibió un permiso renovable de prueba.');
        $response=['access_token'=>'test-token-local','token_type'=>'Bearer','scope'=>GSC_SCOPE];
    } elseif ($c->url===GSC_REVOKE) {
        if ($body!=='token=offline-test-local') throw new Exception('No se recibió la renovación.');
        $response=[];
    } elseif ($c->url==='https://www.googleapis.com/webmasters/v3/sites/https%3A%2F%2Fcicentro.com.co%2F'){
        if ($body!=='' || !in_array('Authorization: Bearer test-token-local',$c->opts[CURLOPT_HTTPHEADER],true))
            throw new Exception('La propiedad se debe consultar con autorización.');
        $response=['siteUrl'=>GSC_SITE,'permissionLevel'=>'siteRestrictedUser'];
    } else {
        if (!in_array('Authorization: Bearer test-token-local',$c->opts[CURLOPT_HTTPHEADER],true))
            throw new Exception('Se esperaba el token de sesión de ensayo');
        $data=$body?json_decode($body,true):[];
        $root='https://www.googleapis.com/webmasters/v3/sites/https%3A%2F%2Fcicentro.com.co%2F';
        if ($c->url===$root.'/searchAnalytics/query') {
            if ($data['type']!=='web' || $data['dataState']!=='final') throw new Exception('Corte equivocado');
            $rows=match($data['dimensions']) {
                ['date'] => [metric([$data['endDate']])],
                ['query'] => [metric(['ACPM'])],
                ['page'] => [metric([GSC_SITE])],
                ['query','page'] => [metric(['ACPM',GSC_SITE])],
            };
            $response=['rows'=>$rows,'responseAggregationType'=>$data['aggregationType']];
        } elseif ($c->url===$root.'/sitemaps/https%3A%2F%2Fcicentro.com.co%2Fsitemap.xml' && $body==='') {
            $response=['contents'=>[['type'=>'web','submitted'=>'42']]];
        } elseif ($c->url==='https://searchconsole.googleapis.com/v1/urlInspection/index:inspect') {
            $response=$data;
        } else throw new Exception('Destino inesperado');
    }
    if (isset($GLOBALS['mock_code'])) $response=['error'=>['message'=>'mensaje interno a descartar']];
    $json=json_encode($response);
    return $c->opts[CURLOPT_WRITEFUNCTION]($c,$json)===strlen($json);
}
"""


class Offline(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir=Path(folder.name)
        (self.dir/'app').mkdir()
        shutil.copy(PHP,self.dir/'app')
        shutil.copy(PHP.with_name('gsc_oauth.php'),self.dir/'app')
        self.env=dict(os.environ,CI_GSC_DB='ci_gsc_'+secrets.token_hex(8))

    def run_php(self,src):
        proc=subprocess.run(['php','-d','disable_functions=curl_init,curl_setopt,curl_setopt_array,curl_exec,curl_getinfo',
            '-d','display_errors=stderr','-d','error_reporting=E_ALL','-r',SETUP+src],env=self.env,cwd=self.dir,
            text=True,capture_output=True)
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertFalse(proc.stderr,proc.stderr)
        if proc.stdout:return json.loads(proc.stdout)

    def test_forms_and_scope(self):
        flags=self.run_php(r"""
        show([
          rejects(fn()=>gsc_request('bad','post')),
          rejects(fn()=>gsc_request('bad','inspect',['inspectionUrl'=>'https://cicentro.com.co.ejemplo.invalid/'])),
          rejects(fn()=>gsc_request('bad','inspect',['inspectionUrl'=>GSC_SITE.'pulso/'])),
          rejects(fn()=>gsc_request('bad','inspect',['inspectionUrl'=>GSC_SITE.'pqr/'])),
          rejects(fn()=>gsc_request('bad','inspect',['inspectionUrl'=>GSC_SITE.'?dato=1'])),
          rejects(fn()=>gsc_request("authorization\r\nheader",'sitemap')),
          rejects(fn()=>gsc_token()),
          rejects(fn()=>gsc_upload(['tmp_name'=>'app/search_console.php','name'=>'ejemplo.csv','error'=>0],'','')),
          rejects(fn()=>gsc_range('2025-02-29','2025-03-01')),
          rejects(fn()=>gsc_range("2025-02-12\x00",'2025-03-01')),
          rejects(fn()=>gsc_range('2025-02-03','2025-02-01')),
          rejects(fn()=>gsc_range('2025-01-01','2025-05-01')),
          rejects(fn()=>gsc_range('2120-01-01','2120-01-01'))]);
        """)
        self.assertTrue(all(flags))

    def test_oauth_refresh_inspect_property_and_revoke(self):
        data=self.run_php(MOCK+r"""
        $t=gsc_oauth_access(gsc_oauth_http('token',['client_id'=>'id-test-local',
            'client_secret'=>'secret-test-local','grant_type'=>'refresh_token',
            'refresh_token'=>'offline-test-local']),false);
        gsc_oauth_site($t);
        if(!gsc_oauth_revoke('offline-test-local'))throw new Exception('Revocación no confirmada.');
        show([gsc_request($t,'sitemap'),gsc_request($t,'inspect',['inspectionUrl'=>GSC_SITE,'siteUrl'=>'https://ejemplo.invalid/'])]);
        """)
        self.assertEqual(data[0]['contents'][0]['submitted'],'42')
        self.assertEqual(data[1],{'inspectionUrl':'https://cicentro.com.co/','siteUrl':'https://cicentro.com.co/','languageCode':'es-CO'})

    def test_aead_and_binding(self):
        data=self.run_php(r"""
        $cfg['key']=bin2hex(random_bytes(32));
        $row=['status'=>'ready','revision'=>2,
            'sealed'=>gsc_oauth_seal(['client_id'=>'prueba','client_secret'=>'ejemplo'],2,'ready')];
        $bad=$row;$bad['sealed'][13]=chr(ord($bad['sealed'][13])^1);
        $r=gsc_oauth_unseal($row)['client_id']==='prueba';
        $r2=rejects(fn()=>gsc_oauth_unseal($bad));
        $r3=rejects(fn()=>gsc_oauth_unseal(['revision'=>1]+$row));
        $cfg['key']=bin2hex(random_bytes(32));
        show([$r,$r2,$r3,rejects(fn()=>gsc_oauth_unseal($row))]);
        """)
        self.assertEqual(data,[True]*4)

    def test_remote_errors_are_not_echoed(self):
        data=self.run_php(MOCK+r"""
        $GLOBALS['mock_code']=403;
        try {gsc_oauth_http('token',['client_secret'=>'never-visible']);}
        catch (DomainException $e){show([$e->getMessage(),gsc_oauth_revoke('test-token-local')]);}
        """)
        self.assertFalse(data[1])
        self.assertNotIn('mensaje interno',data[0])
        self.assertNotIn('never-visible',data[0])

    def test_csv_validations(self):
        data=self.run_php(r"""
        $h="Top pages,Clicks,Impressions,CTR,Position\n";
        $parse=fn($s)=>gsc_csv($s,'2025-03-01','2025-03-14');
        $es=$parse("\xEF\xBB\xBFConsultas principales;Clics;Impresiones;CTR;Posición\r\nenergía solar;27;1.000;2,7%;4,23");
        $en=$parse($h."https://cicentro.com.co/cotizar/,1,10,10%,2.5");
        $days=$parse("Fecha,Clics,Impresiones,CTR,Posición\n14/03/2025,4,8,50%,4");
        show([$es,$en,$days,[
          rejects(fn()=>$parse($h."https://cicentro.com.co.ejemplo.invalid/,1,5,20%,3")),
          rejects(fn()=>$parse($h."https://cicentro.com.co/,-8,5,20%,3")),
          rejects(fn()=>$parse($h."https://cicentro.com.co/,1,5,20%,NaN")),
          rejects(fn()=>$parse($h."https://cicentro.com.co/,1,5,20%,2,3")),
          rejects(fn()=>$parse("archivo.zip")),
          rejects(fn()=>$parse("abc\0xyz")),
          rejects(fn()=>$parse(str_repeat("a",2100000)))]]);
        """)
        self.assertEqual(data[0]['queries'][0]['position'],4.23)
        self.assertEqual(data[0]['queries'][0]['impressions'],1000)
        self.assertEqual(data[1]['pages'][0]['clicks'],1)
        self.assertEqual(data[2]['days'][0]['keys'],['2025-03-14'])
        self.assertTrue(all(data[3]))

    def test_redact_and_no_duplicate(self):
        part=self.run_php(r"""
        $from=$to='2025-03-14';
        $raw=array_map(fn($v)=>metric([$v]),['paneles solares','a@example.invalid','123-456-7890','=SUM(1)','<script>']);
        $pages=array_map(fn($v)=>metric([GSC_SITE.$v]),['','cotizar/','admin/','api/','pqr/','pulso/','cuenta/','x/?id=1','../']);
        show([gsc_part('queries',$raw,$from,$to),gsc_part('pages',$pages,$from,$to),
            rejects(fn()=>gsc_part('pages',[$pages[0],$pages[0]],$from,$to)),
            rejects(fn()=>gsc_part('days',[metric(['2024-01-01'])],$from,$to))]);
        """)
        self.assertEqual([r['query'] for r in part[0]['rows']],['paneles solares'])
        self.assertEqual([r['page'] for r in part[1]['rows']],['/','/cotizar/'])
        self.assertTrue(part[0]['limited'] and part[2] and part[3])

    def test_last_period_and_empty(self):
        d=self.run_php(r"""
        $now=new DateTimeImmutable('2025-04-06T11:00:00-05:00');
        $read=fn($args)=>$args['dimensions']===['date']?[metric(['2025-04-03'])]:[];
        show([gsc_fetch_periods($read,$now),gsc_fetch_periods(fn($args)=>[],$now)]);
        """)
        self.assertEqual([(p['start'],p['end']) for p in d[0]],
            [('2025-03-28','2025-04-03'),('2025-03-21','2025-03-27'),
             ('2025-03-07','2025-04-03'),('2025-02-07','2025-03-06')])
        self.assertEqual(d[1],[])


@unittest.skipUnless(PORT,'Se requiere el puerto de una instancia local efímera')
class Persistencia(unittest.TestCase):
    run_php=Offline.run_php

    def setUp(self):
        Offline.setUp(self)
        self.run_php(DB+'$db->exec("CREATE DATABASE `$name` CHARACTER SET utf8mb4");')
        self.addCleanup(self.run_php,DB+'$db->exec("DROP DATABASE `$name`");')

    def app(self,code):
        return self.run_php(DB+'$db->exec("USE `$name`");'+code)

    def test_schema_empty_and_range(self):
        d=self.app(r"""
        $empty=[gsc_status(),gsc_report()];
        gsc_schema();gsc_schema();
        $status=gsc_ingest([]);
        $a=sample('2025-03-12');$a['end']='2025-03-13';$a['days'][]=metric(['2025-03-13'],2,3,7.5);
        gsc_ingest([$a]); gsc_ingest([$a]);
        show([$empty,$status,gsc_report(),gsc_report('2025-03-10','2025-03-11'),count(gsc_status()['periods'])]);
        """)
        self.assertEqual(d[0][0]['state'],'pending')
        self.assertIsNone(d[0][1]['totals'])
        self.assertEqual(d[1]['state'],'empty')
        self.assertIsNotNone(d[1]['synced_at'])
        self.assertEqual(d[2]['totals'],{'clicks':3,'impressions':10,'ctr':.3,'position':4})
        self.assertEqual(d[2]['pairs'][0]['page'],'/soluciones/')
        self.assertIsNone(d[3]['start'])
        self.assertEqual(d[4],1)

    def test_rollback_and_csv_merge(self):
        d=self.app(r"""
        $day='2025-03-14';
        $csv=fn($s)=>gsc_save([gsc_csv($s,$day,$day)],'csv');
        $terms="Queries,Clicks,Impressions,CTR,Position\nACPM,1,30,3%,2";
        $csv($terms); $csv($terms);
        $csv("Pages,Clicks,Impressions,CTR,Position\nhttps://cicentro.com.co/,2,30,7%,2.3");
        $csvReport=gsc_report();
        $bad=sample('2025-03-15');$bad['days'][0]['clicks']=-1;
        $fail=rejects(fn()=>gsc_ingest([sample(),$bad]));
        $after=gsc_report();gsc_ingest([sample()]);
        show([$csvReport,$fail,$after['source'],rejects(fn()=>$csv($terms)),gsc_status()['periods']]);
        """)
        self.assertEqual(len(d[0]['queries']),1)
        self.assertEqual(len(d[0]['pages']),1)
        self.assertIsNone(d[0]['totals'])
        self.assertTrue(d[1] and d[3])
        self.assertEqual(d[2],'csv')
        self.assertEqual(len(d[4]),1)

    def test_sync_preserves_data_on_error(self):
        d=self.app(MOCK+r"""
        $first=gsc_sync('test-token-local');
        $GLOBALS['mock_code']=403;
        $failed=rejects(fn()=>gsc_sync('test-token-local'));
        show([$first,$failed,gsc_status(),gsc_report()]);
        """)
        self.assertEqual(d[0]['state'],'ready')
        self.assertTrue(d[1])
        self.assertEqual(d[2]['state'],'error')
        self.assertEqual(d[2]['synced_at'],d[0]['synced_at'])
        self.assertNotIn('interno',d[2]['error'])
        self.assertEqual(d[3]['pairs'][0]['query'],'ACPM')
        self.assertEqual(d[3]['source'],'api')

    def test_upload_local_csv(self):
        # Emplear un multipart real mantiene is_uploaded_file() sin excepciones de prueba.
        php = '<?php\n'+SETUP+DB+r"""
        $db->exec("USE `$name`");
        gsc_upload($_FILES['archivo'],'2025-02-01','2025-02-07');
        show(gsc_report());
        """
        (self.dir/'upload.php').write_text(php)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port=sock.getsockname()[1]
        server=subprocess.Popen(['php','-S','127.0.0.1:'+str(port),'upload.php'],cwd=self.dir,env=self.env,
                                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.addCleanup(server.wait,5)
        self.addCleanup(server.terminate)
        for _ in range(50):
            try:
                with socket.create_connection(('127.0.0.1',port),.25):
                    break
            except OSError:
                time.sleep(.05)
        else:
            self.fail('No se pudo abrir el servidor de prueba.')
        boundary=secrets.token_hex(12)
        body=(f'--{boundary}\r\nContent-Disposition: form-data; name="archivo"; filename="Fechas.csv"\r\n'
              'Content-Type: text/csv\r\n\r\nFecha,Clics,Impresiones,CTR,Posición\r\n'
              f'2025-02-05,5,20,25%,2.1\r\n--{boundary}--\r\n').encode()
        client=HTTPConnection('127.0.0.1',port,timeout=4)
        self.addCleanup(client.close)
        client.request('POST','/',body,{'Content-Type':'multipart/form-data; boundary='+boundary})
        response=client.getresponse()
        self.assertEqual(response.status,200)
        report=json.loads(response.read())
        self.assertEqual(report['source'],'csv')
        self.assertEqual(report['totals'],{'clicks':5,'impressions':20,'ctr':.25,'position':2.1})


if __name__=='__main__':
    unittest.main()
