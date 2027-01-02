"""CI Evidencias: contrasta alcance, paginación, sesión y acceso con transporte simulado."""
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]/'production'
SOURCE=(ROOT/'ev_drive.php').read_text(encoding='utf-8')


class DriveContrato(unittest.TestCase):
    def test_solo_metadatos(self):
        self.assertEqual(set(re.findall(r'https://www.googleapis.com/auth/[\w.]+', SOURCE)),
                         {'https://www.googleapis.com/auth/drive.metadata.readonly'})
        self.assertIn("CURLOPT_HTTPGET=>true",SOURCE)
        self.assertIn("CURLOPT_FOLLOWLOCATION=>false",SOURCE)
        self.assertIn("CURLOPT_SSL_VERIFYPEER=>true",SOURCE)
        self.assertIn("in parents and trashed = false",SOURCE)
        self.assertIn("in_array($folder,$record['parents'],true)",SOURCE)
        self.assertIn("user(emailAddress)",SOURCE)
        self.assertNotRegex(SOURCE, r'\b(?:alt=media|webContentLink|thumbnailLink|exportLinks|permissionIds|file_get_contents|file_put_contents)\b')

    def test_no_toca_la_conexion_de_search_console(self):
        self.assertNotRegex(SOURCE,r'\b(?:gsc_oauth_write|gsc_oauth_revoke|gsc_oauth_post|gsc_token|refresh_token)\b')
        self.assertIn("'access_type'=>'online'",SOURCE)
        self.assertIn("'include_granted_scopes'=>'false'",SOURCE)
        self.assertIn("'code_challenge_method'=>'S256'",SOURCE)
        self.assertIn('hash_equals($flow[\'state\'],$state)',SOURCE)
        self.assertIn('openssl_encrypt(',SOURCE)
        self.assertIn('openssl_decrypt(',SOURCE)
        self.assertIn("gsc_oauth_manage()",SOURCE)

    @unittest.skipUnless(shutil.which("php"),"Requiere PHP CLI con OpenSSL")
    def test_sesion_y_consultas(self):
        with TemporaryDirectory() as temp:
            directory=Path(temp)
            shutil.copy2(ROOT/'search_console.php',directory)
            gsc=(ROOT/'gsc_oauth.php').read_text()
            for fn in ('gsc_oauth_http','gsc_oauth_row'):
                gsc=gsc.replace('function '+fn+'(', 'function disabled_'+fn+'(')
            (directory/'gsc_oauth.php').write_text(gsc)
            (directory/'ev_drive.php').write_text(SOURCE.replace(
                'function ev_drive_get(', 'function disabled_ev_drive_get('))
            result=subprocess.run(['php'],cwd=directory,input=MOCK,text=True,capture_output=True,timeout=12)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.strip(),'OK')


MOCK=r"""<?php
declare(strict_types=1);
require 'ev_drive.php';
function audit($event,$target) {}
function abort_http($status) {throw new DomainException('denied');}
function field($key){return $_POST[$key]??'';}
function ok(bool $value):void{if(!$value) throw new LogicException('Fallo de contrato');}
function denied(callable $fn):void{
    try{$fn();}catch(DomainException $e){return;}
    throw new LogicException('Se aceptó una operación no válida');
}
$cfg=['app'=>'site','origin'=>'https://cicentro.com.co','key'=>random_bytes(32)];
$user=['role'=>'admin','id'=>1,'email'=>GSC_ADMIN];
$client=['client_id'=>'local','client_secret'=>'secret','refresh_token'=>'unrelated'];
$record=['revision'=>3,'status'=>'connected','sealed'=>gsc_oauth_seal($client,3,'connected')];
$mode='ok';
$token='ejemplo-access-token-de-prueba';
$folder='Folder_ABC123456';
$flow=['actor'=>1,'pkce'=>gsc_b64(random_bytes(64)),'state'=>'ev_state','expires'=>time()+600,'client'=>'local'];
$_SESSION=['csrf'=>'csrf','ev_drive_flow'=>$flow,'gsc_flow'=>['original']];
$_GET=['code'=>'ficticio','state'=>'otro'];
function gsc_oauth_row():array {global $record;return $record;}
function gsc_oauth_http($op,$fields):array {
    global $token,$flow,$mode;
    ok($op==='token' && !isset($fields['refresh_token']));
    ok($fields['grant_type']==='authorization_code' && $fields['code_verifier']===$flow['pkce']);
    ok($fields['redirect_uri']===GSC_CALLBACK);
    return ['scope'=>EV_DRIVE_SCOPE.($mode==='extra'?' '.GSC_SCOPE:''),'expires_in'=>3600,
        'token_type'=>'Bearer','access_token'=>$token];
}
function ev_drive_get($path,$access,$params):array {
    global $folder,$token,$mode;
    ok($access===$token);
    if($path==='about') return ['user'=>['emailAddress'=>$mode==='wrong'?'otro@example.invalid':GSC_ADMIN]];
    if($path==='files/'.$folder) return ['name'=>'Material','mimeType'=>EV_DRIVE_FOLDER,'driveId'=>'shared','trashed'=>false];
    ok($path==='files' && $params['corpora']==='drive' && $params['driveId']==='shared');
    ok(str_contains($params['q'],"'".$folder."' in parents"));
    if(isset($params['pageToken'])){
        ok($params['pageToken']==='abc+/=');
        return ['files'=>[]];
    }
    $file=['id'=>'Folder_1234567','name'=>'Subcarpeta','mimeType'=>EV_DRIVE_FOLDER,'modifiedTime'=>'2027-01-01T00:00:00Z',
            'parents'=>[$mode==='foreign'?'other':$folder]];
    return ['files'=>[$file,['id'=>'id_1234567890','name'=>'Foto.jpg','size'=>'222','mimeType'=>'image/jpeg']+$file],
        'nextPageToken'=>'abc+/=', 'incompleteSearch'=>$mode==='partial'];
}
denied('ev_drive_exchange');
ok(isset($_SESSION['ev_drive_flow']));
$_GET['state']='ev_state';
foreach(['wrong','extra'] as $mode) {
    $_SESSION['ev_drive_flow']=$flow;
    denied('ev_drive_exchange');
    ok(!ev_drive_connected() && !isset($_SESSION['ev_drive_flow']));
}
$mode='ok';
$_SESSION['ev_drive_flow']=$flow;
ev_drive_exchange();
denied('ev_drive_exchange');
ok(ev_drive_connected() && !str_contains(serialize($_SESSION),$token));
ok(!str_contains(serialize($_SESSION),'unrelated'));
denied(fn()=>ev_drive_list("bad' or 1"));
$result=ev_drive_list($folder);
ok(count($result['files'])===2 && $result['files'][1]['size']==='222' && $result['files'][0]['size']===null);
ok(ev_drive_list($folder,$result['nextPageToken'])['files']===[]);
foreach(['partial','foreign'] as $mode) denied(fn()=>ev_drive_list($folder));
$saved=$_SESSION['ev_drive_access'];
$_SESSION['ev_drive_access']['expires']+=1;
ok(!ev_drive_connected());
$_SESSION['ev_drive_access']=$saved;
$user['role']='editor';
ok(!ev_drive_connected());
denied(fn()=>ev_drive_list($folder));
$user['role']='admin';
$_SERVER['REQUEST_METHOD']='POST';
denied('ev_drive_disconnect');
$_POST['_csrf']='csrf';
ev_drive_disconnect();
ok(!ev_drive_connected() && $_SESSION['gsc_flow']===['original']);
ok(gsc_oauth_unseal($record)===$client);
echo 'OK';
"""

if __name__=='__main__':
    unittest.main()
