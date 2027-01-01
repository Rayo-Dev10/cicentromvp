<?php
declare(strict_types=1);

/**
 * OAuth web del sitio oficial. No usa identidades de servicio ni delegación.
 * Solo se solicita lectura de Search Console. La identidad anotada en «by»
 * pertenece al administrador local, nunca se deduce de la selección de Google.
 * El estado y el verificador PKCE viven en la sesión. El acceso de corta duración
 * solo vive en memoria. Las mutaciones comparten el bloqueo de la tarea diaria.
 */
const GSC_ADMIN='analistadata@cicentro.com.co';
const GSC_PROJECT='ci-centro-visibilidad';
const GSC_RETURN='/admin/inteligencia/google/retorno';
const GSC_CALLBACK='https://cicentro.com.co'.GSC_RETURN;
const GSC_PANEL='/admin/inteligencia?vista=visibilidad#google';
const GSC_AUTH='https://accounts.google.com/o/oauth2/v2/auth';
const GSC_REVOKE='https://oauth2.googleapis.com/revoke';

function gsc_oauth_manage(): bool {
    global $user,$cfg;
    return ($cfg['app']??'')==='site' && ($cfg['origin']??'').'/'===GSC_SITE &&
        ($user['role']??'')==='admin' && !empty($user['id']) &&
        strtolower((string)($user['email']??''))===GSC_ADMIN;
}
function gsc_oauth_schema(): void {
    q("CREATE TABLE IF NOT EXISTS ic_oauth (
        id TINYINT UNSIGNED PRIMARY KEY, revision BIGINT UNSIGNED NOT NULL,
        status VARCHAR(16) NOT NULL, sealed BLOB NULL,
        authorized_at DATETIME NULL, changed_at DATETIME NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");
    q("INSERT IGNORE INTO ic_oauth(id,revision,status,changed_at) VALUES(1,0,'missing',NOW())");
}
function gsc_oauth_row(): array {
    gsc_authorize();
    if (function_exists('q')) {
        try {
            $row=q('SELECT revision,status,sealed,authorized_at FROM ic_oauth WHERE id=1')->fetch();
            if ($row) return $row;
        } catch(PDOException $e) {
            if ($e->getCode()!=='42S02') throw $e;
        }
    }
    return ['revision'=>0,'status'=>'missing','sealed'=>null,'authorized_at'=>null];
}
function gsc_oauth_key(): string {
    global $cfg;
    gsc_check(is_string($cfg['key']??null) && strlen($cfg['key'])>=32 &&
        function_exists('openssl_encrypt') && function_exists('openssl_decrypt') &&
        in_array('aes-256-gcm',openssl_get_cipher_methods(),true),
        'El servidor no tiene disponible la protección de credenciales.');
    return hash_hkdf('sha256',$cfg['key'],32,'ci.gsc.oauth.web.v1|'.GSC_SITE);
}
function gsc_oauth_seal(#[SensitiveParameter] array $data,int $rev,string $status): string {
    $iv=random_bytes(12);
    $ct=openssl_encrypt(json_encode($data,JSON_THROW_ON_ERROR),'aes-256-gcm',gsc_oauth_key(),
        OPENSSL_RAW_DATA,$iv,$tag,"google|$rev|$status",16);
    gsc_check($ct!==false && strlen($tag)===16,'No se pudo proteger el cliente de Google.');
    return $iv.$tag.$ct;
}
function gsc_oauth_unseal(#[SensitiveParameter] array $row): array {
    $box=$row['sealed'];
    $error='La conexión guardada no se puede leer. Revisa la configuración del servidor.';
    gsc_check(is_string($box) && strlen($box)>28,$error);
    $plain=openssl_decrypt(substr($box,28),'aes-256-gcm',gsc_oauth_key(),OPENSSL_RAW_DATA,
        substr($box,0,12),substr($box,12,16),'google|'.$row['revision'].'|'.$row['status']);
    gsc_check(is_string($plain),$error);
    $data=json_decode($plain,true,8,JSON_THROW_ON_ERROR);
    gsc_check(is_array($data) && isset($data['client_id'],$data['client_secret']) &&
        ($row['status']!=='connected'||isset($data['refresh_token'])),$error);
    return $data;
}
function gsc_oauth_status(): array {
    $row=gsc_oauth_row();
    $state=$row['status'];
    $linked=$state==='connected';
    if($state!=='missing'){
        try { gsc_oauth_unseal($row); } catch(Throwable $e) { $state='unreadable'; }
    }
    return ['state'=>$state,'by'=>$linked?GSC_ADMIN:null,'connected_at'=>$row['authorized_at'],
        'has_client'=>$state!=='missing','has_grant'=>$linked,'can_manage'=>gsc_oauth_manage()];
}
function gsc_oauth_write(int $revision,string $state,#[SensitiveParameter] array $data): void {
    $sealed=$state==='missing'?null:gsc_oauth_seal($data,$revision+1,$state);
    $when=$state==='connected'?'NOW()':'NULL';
    $s=q("UPDATE ic_oauth SET revision=revision+1,status=?,sealed=?,authorized_at=$when,changed_at=NOW()
        WHERE id=1 AND revision=?",[$state,$sealed,$revision]);
    gsc_check($s->rowCount()===1,'La conexión cambió. Vuelve a abrir Visibilidad.');
}
function gsc_oauth_reset_status(): void {
    q('UPDATE ic_control SET last_message=NULL WHERE id=1');
    q("UPDATE gsc_sync_state SET state='pending',error=NULL WHERE id=1 AND state='error'");
}
function gsc_lock(): void {
    gsc_check((int)q("SELECT GET_LOCK('cicentro_gsc_actualizar',0)")->fetchColumn()===1,
        'Ya hay una actualización en curso. Vuelve a intentarlo en unos minutos.');
}
function gsc_unlock(): void { q("SELECT RELEASE_LOCK('cicentro_gsc_actualizar')"); }

function gsc_oauth_client(#[SensitiveParameter] string $raw): array {
    $error='Selecciona el JSON del cliente OAuth de tipo Aplicación web del proyecto '.GSC_PROJECT.'.';
    gsc_check(strlen($raw)<=32768,$error);
    $json=json_decode($raw,true,10);
    $web=$json['web']??null;
    gsc_check(is_array($web) && count($json)===1 && ($web['project_id']??'')===GSC_PROJECT &&
        is_string($web['client_id']??null) &&
        preg_match('/\A[0-9]{4,24}-[a-zA-Z0-9_-]{6,128}\.apps\.googleusercontent\.com\z/',$web['client_id']) &&
        is_string($web['client_secret']??null) &&
        preg_match('/\A[A-Za-z0-9._~-]{20,256}\z/',$web['client_secret']),$error);
    gsc_check(($web['redirect_uris']??null)===[GSC_CALLBACK],
        'Usa un cliente web dedicado cuyo único URI de redirección sea '.GSC_CALLBACK.'. Si ya no tienes el secreto, revisa su renovación en Google Cloud.');
    // No se acepta ningún destino de red proporcionado por el archivo.
    return ['client_id'=>$web['client_id'],'client_secret'=>$web['client_secret']];
}
function gsc_oauth_uploaded(array $file): array {
    $tmp=$file['tmp_name']??null;
    $err='Selecciona el JSON del cliente web de Google de hasta 32 KB.';
    gsc_check(($file['error']??null)===UPLOAD_ERR_OK && is_string($tmp) && is_uploaded_file($tmp) &&
        is_string($file['name']??null) && str_ends_with(strtolower($file['name']),'.json') &&
        ($file['size']??PHP_INT_MAX)<=32768,$err);
    $raw=file_get_contents($tmp,false,null,0,32769);
    gsc_check(is_string($raw),$err);
    return gsc_oauth_client($raw);
}

/** Las respuestas remotas nunca llegan al registro de errores ni al navegador. */
function gsc_oauth_http(string $op,#[SensitiveParameter] array $fields=[],#[SensitiveParameter] string $bearer=''): array {
    gsc_authorize();
    $url=match($op){
        'token'=>GSC_OAUTH, 'revoke'=>GSC_REVOKE,
        'site'=>'https://www.googleapis.com/webmasters/v3/sites/'.rawurlencode(GSC_SITE),
        default=>throw new LogicException('Operación OAuth inválida.')
    };
    $get=$op==='site';
    $error='No se completó la comunicación segura con Google. Inténtalo más tarde.';
    gsc_check(function_exists('curl_init'),$error);
    $headers=['Accept: application/json'];
    if ($get) {
        gsc_check(gsc_oauth_valid_token($bearer),$error);
        $headers[]='Authorization: Bearer '.$bearer;
    } else $headers[]='Content-Type: application/x-www-form-urlencoded';
    $buf='';
    $curl=curl_init($url);
    gsc_check($curl!==false,$error);
    $opts=[CURLOPT_HTTPHEADER=>$headers,CURLOPT_PROTOCOLS=>CURLPROTO_HTTPS,
        CURLOPT_FOLLOWLOCATION=>false,CURLOPT_SSL_VERIFYPEER=>true,CURLOPT_SSL_VERIFYHOST=>2,
        CURLOPT_CONNECTTIMEOUT=>5,CURLOPT_TIMEOUT=>12,
        CURLOPT_WRITEFUNCTION=>static function($ch,string $piece)use(&$buf): int{
            if(strlen($buf)+strlen($piece)>65536)return 0;
            $buf.=$piece;return strlen($piece);
        }];
    if (!$get) $opts[CURLOPT_POSTFIELDS]=http_build_query($fields,'','&',PHP_QUERY_RFC3986);
    gsc_check(curl_setopt_array($curl,$opts) && curl_exec($curl)!==false,$error);
    $code=(int)curl_getinfo($curl,CURLINFO_RESPONSE_CODE);
    $reply=json_decode($buf,true,12);
    if($op==='revoke' && $code===200) return [];
    if($code!==200) {
        if ($op==='token' && in_array($code,[400,401],true) &&
            in_array($reply['error']??null,['invalid_grant','invalid_client','unauthorized_client'],true))
            throw new DomainException($reply['error']);
        if ($get && in_array($code,[403,404],true)) throw new DomainException('site_denied');
        throw new DomainException($error);
    }
    gsc_check(is_array($reply)&&!isset($reply['error']),$error);
    return $reply;
}
function gsc_oauth_valid_token(mixed $s): bool {
    return is_string($s) && preg_match('~\A[A-Za-z0-9._+/=\x7e-]{10,8192}\z~',$s)===1;
}
function gsc_oauth_access(#[SensitiveParameter] array $r,bool $first): string {
    gsc_check(strtolower((string)($r['token_type']??''))==='bearer' &&
        gsc_oauth_valid_token($r['access_token']??null),'invalid_token');
    gsc_check(($r['scope']??($first?null:GSC_SCOPE))===GSC_SCOPE,'invalid_scope');
    return $r['access_token'];
}
function gsc_oauth_site(#[SensitiveParameter] string $access): void {
    $site=gsc_oauth_http('site',[],$access);
    gsc_check(($site['siteUrl']??'')===GSC_SITE && in_array($site['permissionLevel']??'',
        ['siteOwner','siteFullUser','siteRestrictedUser'],true),'site_denied');
}
function gsc_token(): string {
    gsc_authorize();
    $row=gsc_oauth_row();
    gsc_check($row['status']==='connected','Conecta Google desde Visibilidad.');
    $data=gsc_oauth_unseal($row);
    try {
        $r=gsc_oauth_http('token',['grant_type'=>'refresh_token']+$data);
        $access=gsc_oauth_access($r,false);
        if (array_key_exists('refresh_token',$r) && $data['refresh_token']!==$r['refresh_token']) {
            gsc_check(gsc_oauth_valid_token($r['refresh_token']),'invalid_token');
            $data['refresh_token']=$r['refresh_token'];
            gsc_oauth_write((int)$row['revision'],'connected',$data);
        }
        return $access;
    } catch(DomainException $e){
        if(in_array($e->getMessage(),['invalid_grant','invalid_client','unauthorized_client','invalid_scope'],true)){
            unset($data['refresh_token']);
            gsc_oauth_write((int)$row['revision'],'revoked',$data);
            throw new DomainException('La autorización de Google venció o dejó de ser válida. Vuelve a conectar desde Visibilidad.');
        }
        throw new DomainException('La renovación quedó pendiente. Reintenta la sincronización.');
    }
}

function gsc_oauth_flash(string $msg): never {
    $_SESSION['ic_google_flash']=$msg;
    header('Location: '.GSC_PANEL,true,303);
    exit;
}
/** Puente GET sin JS ni recursos de terceros. Mantiene form-action 'self'. */
function gsc_oauth_start(#[SensitiveParameter] array $row): never {
    global $user;
    gsc_check(in_array($row['status'],['ready','revoked'],true),'Revisa el estado de la conexión antes de continuar.');
    $data=gsc_oauth_unseal($row);
    $state=gsc_b64(random_bytes(32));
    $verifier=gsc_b64(random_bytes(64));
    $_SESSION['gsc_flow']=['state'=>$state,'pkce'=>$verifier,'expires'=>time()+600,
        'actor'=>(int)$user['id'],'revision'=>(int)$row['revision']];
    $url=GSC_AUTH.'?'.http_build_query([
        'client_id'=>$data['client_id'],'redirect_uri'=>GSC_CALLBACK,'response_type'=>'code',
        'access_type'=>'offline','prompt'=>'select_account consent','scope'=>GSC_SCOPE,
        'include_granted_scopes'=>'false','login_hint'=>GSC_ADMIN,'state'=>$state,
        'code_challenge_method'=>'S256','code_challenge'=>gsc_b64(hash('sha256',$verifier,true))
    ],'','&',PHP_QUERY_RFC3986);
    audit('google.iniciar','visibilidad');
    session_write_close();
    header('Referrer-Policy: no-referrer');
    header('Content-Type: text/html; charset=utf-8');
    echo '<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'.
        '<meta http-equiv="refresh" content="0;url='.h($url).'"><title>Conectar con Google | C.I. Centro</title></head>'.
        '<body><main><p>Abriendo Google para autorizar la lectura de Search Console.</p><a rel="noreferrer" href="'.h($url).
        '">Continuar en Google</a></main></body></html>';
    exit;
}
function gsc_oauth_revoke(#[SensitiveParameter] mixed $token): bool {
    if (!gsc_oauth_valid_token($token)) return false;
    try {gsc_oauth_http('revoke',['token'=>$token]);return true;}
    catch(Throwable $e){return false;}
}
function gsc_oauth_post(string $action): never {
    if(!gsc_oauth_manage() || $_SERVER['REQUEST_METHOD']!=='POST' ||
        empty($_SESSION['csrf']) || !hash_equals($_SESSION['csrf'],field('_csrf'))) abort_http(403);
    throttle('google-oauth',15);
    if(in_array($action,['oauth_desconectar','oauth_retirar'],true))
        gsc_check(field('confirmar')==='1','Confirma la operación antes de continuar.');
    if($action==='oauth_conectar') gsc_oauth_start(gsc_oauth_row());
    $client=$action==='oauth_cliente'?gsc_oauth_uploaded($_FILES['cliente']??[]):[];
    gsc_lock();
    try {
        $row=gsc_oauth_row();
        $revision=(int)$row['revision'];
        $connected=$row['status']==='connected';
        switch($action){
            case 'oauth_cliente':
                gsc_check($row['status']==='missing','Retira el cliente anterior antes de instalar otro.');
                gsc_oauth_write($revision,'ready',$client);
                $msg='Cliente guardado. Pulsa «Conectar con Google» y selecciona '.GSC_ADMIN.'.';
                break;
            case 'oauth_desconectar':
                gsc_check($connected,'La autorización ya se retiró.');
                try { $data=gsc_oauth_unseal($row); } catch(Throwable $e) { $data=[]; }
                $revoked=gsc_oauth_revoke($data['refresh_token']??null);
                unset($data['refresh_token']);
                gsc_oauth_write($revision,$data?'ready':'missing',$data);
                $msg=$revoked?'Google confirmó la revocación. Desconectamos el panel y conservamos los informes.':
                    'Se eliminó el acceso local. Revisa y retira el permiso de C.I. Centro en las conexiones de tu cuenta de Google. La revocación remota no se pudo confirmar.';
                if(!$revoked) audit('google.revocacion_pendiente','visibilidad');
                break;
            case 'oauth_retirar':
                gsc_check(!$connected,'Desconecta Google antes de retirar el cliente.');
                gsc_oauth_write($revision,'missing',[]);
                $msg='Se retiró el cliente de este panel. Los informes se conservaron.';
                break;
            default: abort_http(400);
        }
        unset($_SESSION['gsc_flow']);
        gsc_oauth_reset_status();
        audit('google.'.$action,'visibilidad');
    } finally {gsc_unlock();}
    gsc_oauth_flash($msg);
}
function gsc_oauth_callback(): never {
    global $user;
    header('Referrer-Policy: no-referrer');
    if($_SERVER['REQUEST_METHOD']!=='GET') abort_http(405);
    if(!gsc_oauth_manage()) abort_http(403);
    $flow=$_SESSION['gsc_flow']??null;
    $state=$_GET['state']??null;
    if(!is_array($flow)||!is_string($state)||!hash_equals($flow['state'],$state)||
        $flow['actor']!==(int)$user['id']||$flow['expires']<=time())
        gsc_oauth_flash('Esta autorización ya no es válida. Inicia la conexión de nuevo en esta misma pestaña.');
    unset($_SESSION['gsc_flow']);
    if(isset($_GET['error'])) gsc_oauth_flash('La autorización no se completó. Puedes volver a conectar cuando quieras.');
    $code=$_GET['code']??null;
    if (!is_string($code)||!preg_match('/\A[\x21-\x7e]{1,4096}\z/',$code)||
        (isset($_GET['iss'])&&$_GET['iss']!=='https://accounts.google.com'))
        gsc_oauth_flash('Google no entregó una autorización válida. Inicia la conexión nuevamente.');
    $saved=false;
    try {
        gsc_lock();
        try {
            $row=gsc_oauth_row();
            gsc_check((int)$row['revision']===$flow['revision'] &&
                in_array($row['status'],['ready','revoked'],true),'changed');
            $data=gsc_oauth_unseal($row);
            $reply=gsc_oauth_http('token',$data+[
                'grant_type'=>'authorization_code','redirect_uri'=>GSC_CALLBACK,
                'code'=>$code,'code_verifier'=>$flow['pkce']]);
            $access=gsc_oauth_access($reply,true);
            gsc_check(gsc_oauth_valid_token($reply['refresh_token']??null),'missing_refresh');
            gsc_oauth_site($access);
            $data['refresh_token']=$reply['refresh_token'];
            gsc_oauth_write($flow['revision'],'connected',$data);
            $saved=true;
            gsc_oauth_reset_status();
            audit('google.conexion','visibilidad');
        } finally {gsc_unlock();}
        $msg='Google confirmó acceso de lectura a cicentro.com.co. Pulsa «Sincronizar ahora» para cargar los informes.';
    } catch(Throwable $e){
        // Nunca mostrar ni registrar los parámetros del retorno, tokens o respuestas de Google.
        $msg=match($e->getMessage()){
            'site_denied'=>'La cuenta elegida no pudo leer la propiedad https://cicentro.com.co/. Verifica la API y el acceso de '.GSC_ADMIN.'.',
            'invalid_scope'=>'No se confirmó exclusivamente el permiso de lectura. Revisa el cliente y autoriza solo Search Console.',
            'missing_refresh'=>'Google no concedió acceso para la tarea diaria. Vuelve a conectar y confirma el permiso.',
            'invalid_grant'=>'El código venció o ya fue utilizado. Inicia la conexión nuevamente.',
            'invalid_client','unauthorized_client'=>'Google rechazó el cliente web. Revisa su configuración y su secreto en Google Cloud.',
            'changed'=>'La configuración cambió durante la autorización. Inicia la conexión nuevamente.',
            default=>'No se pudo completar la verificación. Revisa la conexión y vuelve a intentarlo.'
        };
        if(!$saved && isset($reply)) $msg.=' Comprueba en tu cuenta de Google si hay un permiso pendiente de retirar.';
    }
    gsc_oauth_flash($msg);
}
