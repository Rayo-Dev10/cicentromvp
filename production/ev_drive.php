<?php
declare(strict_types=1);

/**
 * CI Evidencias usa el cliente web existente y un permiso independiente y temporal.
 * Solo el navegador del administrador que inició el flujo puede completarlo.
 * No usa, renueva ni revoca la autorización de Search Console. Drive se lee
 * exclusivamente mediante about.get, files.get (carpeta) y files.list.
 */
require_once __DIR__.'/search_console.php';
const EV_DRIVE_SCOPE='https://www.googleapis.com/auth/drive.metadata.readonly';
const EV_DRIVE_FOLDER='application/vnd.google-apps.folder';
const EV_DRIVE_PANEL='/admin/evidencias';

function ev_drive_guard(): void {
    if(!gsc_oauth_manage()) abort_http(403);
}
function ev_drive_post_guard(): void {
    ev_drive_guard();
    if(($_SERVER['REQUEST_METHOD']??'')!=='POST' || empty($_SESSION['csrf']) ||
        !hash_equals($_SESSION['csrf'],field('_csrf'))) abort_http(403);
}
function ev_drive_client(): array {
    ev_drive_guard();
    $row=gsc_oauth_row();
    gsc_check(in_array($row['status'],['ready','connected','revoked'],true),
        'Falta el cliente web de Google de Inteligencia comercial.');
    $credentials=gsc_oauth_unseal($row);
    return ['client_id'=>$credentials['client_id'],'client_secret'=>$credentials['client_secret']];
}
function ev_drive_start(): never {
    global $user;
    ev_drive_post_guard();
    throttle('ev-drive-start',12);
    $client=ev_drive_client();
    $state='ev_'.gsc_b64(random_bytes(32));
    $verifier=gsc_b64(random_bytes(64));
    unset($_SESSION['ev_preview']);
    $_SESSION['ev_drive_flow']=['actor'=>(int)$user['id'],'expires'=>time()+600,
        'state'=>$state,'pkce'=>$verifier,'client'=>$client['client_id']];
    $url=GSC_AUTH.'?'.http_build_query([
        'client_id'=>$client['client_id'],'response_type'=>'code','redirect_uri'=>GSC_CALLBACK,
        'access_type'=>'online','include_granted_scopes'=>'false','scope'=>EV_DRIVE_SCOPE,
        'prompt'=>'select_account','login_hint'=>GSC_ADMIN,'state'=>$state,
        'code_challenge_method'=>'S256','code_challenge'=>gsc_b64(hash('sha256',$verifier,true))
    ],'','&',PHP_QUERY_RFC3986);
    audit('evidencias.drive.iniciar','drive');
    session_write_close();
    // La página intermedia evita enviar el formulario de la consola fuera del sitio.
    header('Referrer-Policy: no-referrer');
    header('Content-Type: text/html; charset=utf-8');
    echo '<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'.
        '<meta http-equiv="refresh" content="0;url='.h($url).'"><title>CI Evidencias | Drive</title></head>'.
        '<body><main><p>Abriendo Google para autorizar la lectura de metadatos de Drive.</p>'.
        '<a rel="noreferrer" href="'.h($url).'">Continuar en Google</a></main></body></html>';
    exit;
}

/** No se aceptan URL, consultas ni máscaras de campos suministradas por el navegador. */
function ev_drive_get(string $resource,#[SensitiveParameter] string $token,array $params): array {
    ev_drive_guard();
    $error='No se pudo leer la información de Drive. Inténtalo nuevamente.';
    gsc_check(function_exists('curl_init') && gsc_oauth_valid_token($token) &&
        preg_match('~\A(?:about|files(?:/[A-Za-z0-9_-]{10,255})?)\z~',$resource)===1,$error);
    $url='https://www.googleapis.com/drive/v3/'.$resource.'?'.http_build_query($params,'','&',PHP_QUERY_RFC3986);
    $ch=curl_init($url);
    $buf='';
    gsc_check($ch!==false && curl_setopt_array($ch,[
        CURLOPT_HTTPGET=>true, CURLOPT_FOLLOWLOCATION=>false, CURLOPT_PROTOCOLS=>CURLPROTO_HTTPS,
        CURLOPT_SSL_VERIFYHOST=>2, CURLOPT_SSL_VERIFYPEER=>true,
        CURLOPT_CONNECTTIMEOUT=>5, CURLOPT_TIMEOUT=>15,
        CURLOPT_HTTPHEADER=>['Accept: application/json','Authorization: Bearer '.$token],
        CURLOPT_WRITEFUNCTION=>static function($curl,string $part)use(&$buf): int{
            if(strlen($buf)+strlen($part)>1048576) return 0;
            $buf.=$part;
            return strlen($part);
        }
    ]) && curl_exec($ch)!==false,$error);
    $status=(int)curl_getinfo($ch,CURLINFO_RESPONSE_CODE);
    $data=json_decode($buf,true,16);
    if($status===401) {
        unset($_SESSION['ev_drive_access']);
        throw new DomainException('La sesión de Drive venció. Conecta Drive otra vez.');
    }
    if($status===403) {
        $reason=$data['error']['errors'][0]['reason']??'';
        if($reason==='accessNotConfigured' || ($data['error']['details'][0]['reason']??'')==='SERVICE_DISABLED')
            throw new DomainException('Habilita Google Drive API en el proyecto '.GSC_PROJECT.' y vuelve a conectar Drive.');
        if(in_array($reason,['rateLimitExceeded','userRateLimitExceeded'],true))
            throw new DomainException('Google limitó las consultas de Drive. Inténtalo más tarde.');
        throw new DomainException('Google denegó la lectura. Revisa la API de Drive, la cuenta y el acceso a la carpeta.');
    }
    if($status===404) throw new DomainException('Carpeta no disponible para la cuenta institucional. Revisa el ID y el acceso.');
    if($status===400) throw new DomainException('Drive no aceptó la consulta. Revisa el ID y vuelve a la primera página.');
    if($status===429) throw new DomainException('Google limitó las consultas de Drive. Inténtalo más tarde.');
    gsc_check($status===200 && is_array($data) && !isset($data['error']),$error);
    return $data;
}

// Cifrado separado por propósito, sesión y usuario. Una sesión no se puede
// reutilizar en otra. Nunca se persiste el permiso en la base de datos.
function ev_drive_key(): string {
    global $user;
    ev_drive_guard();
    return hash_hkdf('sha256',gsc_oauth_key(),32,'ci.evidencias.drive.v1|'.$user['id'].'|'.session_id());
}
function ev_drive_store(#[SensitiveParameter] array $reply): void {
    gsc_check(($reply['scope']??'')===EV_DRIVE_SCOPE,
        'Autoriza únicamente la consulta de metadatos de Drive.');
    $token=$reply['access_token']??null;
    gsc_check(gsc_oauth_valid_token($token) && strtolower((string)($reply['token_type']??''))==='bearer'
        && (int)($reply['expires_in']??0)>60,'Google no entregó un acceso temporal válido.');
    $expires=time()+min(3600,(int)$reply['expires_in'])-45;
    $about=ev_drive_get('about',$token,['fields'=>'user(emailAddress)']);
    gsc_check(strtolower((string)($about['user']['emailAddress']??''))===GSC_ADMIN,
        'Conecta Drive con '.GSC_ADMIN.'. No se aceptó la cuenta seleccionada.');
    $iv=random_bytes(12);
    $body=openssl_encrypt($token,'aes-256-gcm',ev_drive_key(),OPENSSL_RAW_DATA,$iv,$tag,(string)$expires,16);
    gsc_check($body!==false && strlen($tag)===16,'No fue posible proteger el acceso de Drive.');
    $_SESSION['ev_drive_access']=['expires'=>$expires,'box'=>base64_encode($iv.$tag.$body)];
}
function ev_drive_token(): string {
    ev_drive_guard();
    $row=$_SESSION['ev_drive_access']??[];
    $expires=(int)($row['expires']??0);
    $box=base64_decode((string)($row['box']??''),true);
    if($expires>time() && is_string($box) && strlen($box)>28) {
        $token=openssl_decrypt(substr($box,28),'aes-256-gcm',ev_drive_key(),OPENSSL_RAW_DATA,
            substr($box,0,12),substr($box,12,16),(string)$expires);
        if(gsc_oauth_valid_token($token)) return $token;
    }
    unset($_SESSION['ev_drive_access']);
    throw new DomainException('Conecta Drive para consultar la carpeta.');
}
function ev_drive_connected(): bool {
    if(!gsc_oauth_manage()) return false;
    try {ev_drive_token();return true;} catch(DomainException $e){return false;}
}
function ev_drive_disconnect(): void {
    ev_drive_post_guard();
    unset($_SESSION['ev_drive_flow'],$_SESSION['ev_drive_access']);
    audit('evidencias.drive.cerrar','drive');
}

function ev_drive_exchange(): void {
    global $user;
    ev_drive_guard();
    $flow=$_SESSION['ev_drive_flow']??null;
    $state=$_GET['state']??null;
    gsc_check(is_array($flow) && is_string($state) && str_starts_with($state,'ev_') &&
        hash_equals($flow['state'],$state) && $flow['actor']===(int)$user['id'] && $flow['expires']>time(),
        'Este intento de conexión ya no es válido. Vuelve a conectar desde CI Evidencias.');
    unset($_SESSION['ev_drive_flow']);
    gsc_check(!isset($_GET['error']),'La autorización de Drive no se completó.');
    $code=$_GET['code']??null;
    gsc_check(is_string($code) && preg_match('/\A[\x21-\x7e]{1,4096}\z/',$code)===1 &&
        (!isset($_GET['iss']) || $_GET['iss']==='https://accounts.google.com'),
        'Google no entregó una autorización válida.');
    $client=ev_drive_client();
    gsc_check($client['client_id']===$flow['client'],'Cambió el cliente de Google. Vuelve a iniciar la conexión.');
    try {
        $reply=gsc_oauth_http('token',$client+['grant_type'=>'authorization_code','redirect_uri'=>GSC_CALLBACK,
            'code'=>$code,'code_verifier'=>$flow['pkce']]);
    } catch(DomainException $e) {
        throw new DomainException('No se pudo confirmar la autorización con Google. Vuelve a conectar Drive.');
    }
    ev_drive_store($reply);
}
function ev_drive_callback(): never {
    header('Referrer-Policy: no-referrer');
    if(($_SERVER['REQUEST_METHOD']??'')!=='GET') abort_http(405);
    try {
        ev_drive_exchange();
        audit('evidencias.drive.conectar','drive');
        $msg='Drive institucional conectado temporalmente. Puedes consultar los metadatos de una carpeta.';
    } catch(DomainException $e) {
        $msg=$e->getMessage();
    } catch(Throwable $e) {
        $msg='No fue posible verificar el acceso de Drive. Vuelve a intentarlo.';
    }
    $_SESSION['flash']=$msg;
    redirect_to(EV_DRIVE_PANEL.'?vista=drive');
}

function ev_drive_list(string $folder,string $pageToken=''): array {
    ev_drive_guard();
    gsc_check(preg_match('/\A[A-Za-z0-9_-]{10,255}\z/',$folder)===1,'Indica el ID de una carpeta de Drive.');
    gsc_check(strlen($pageToken)<=8192 && !preg_match('/[\x00-\x1f\x7f]/',$pageToken),
        'Página no válida. Vuelve a consultar la carpeta.');
    $token=ev_drive_token();
    $info=ev_drive_get('files/'.$folder,$token,['supportsAllDrives'=>'true','fields'=>'name,mimeType,trashed,driveId']);
    gsc_check(($info['mimeType']??'')===EV_DRIVE_FOLDER && empty($info['trashed']) && is_string($info['name']??null),
        'Selecciona una carpeta de Drive que no esté en la papelera.');
    $params=['q'=>"'".$folder."' in parents and trashed = false and mimeType != 'application/vnd.google-apps.shortcut'",
        'pageSize'=>100,'supportsAllDrives'=>'true','includeItemsFromAllDrives'=>'true','spaces'=>'drive',
        'orderBy'=>'folder,name_natural','fields'=>'nextPageToken,incompleteSearch,files(id,name,mimeType,modifiedTime,size,parents)'];
    if(!empty($info['driveId'])) {
        $params['corpora']='drive';
        $params['driveId']=$info['driveId'];
    }
    if($pageToken!=='') $params['pageToken']=$pageToken;
    $result=ev_drive_get('files',$token,$params);
    gsc_check(empty($result['incompleteSearch']) && is_array($result['files']??null),
        'Google devolvió un listado incompleto. Vuelve a consultar la carpeta.');
    $files=[];
    foreach($result['files'] as $record) {
        gsc_check(is_string($record['id']??null) && is_string($record['name']??null) &&
            is_string($record['mimeType']??null) && is_string($record['modifiedTime']??null) &&
            is_array($record['parents']??null) && in_array($folder,$record['parents'],true),
            'No se pudo verificar la carpeta de origen. Actualiza el listado.');
        if($record['mimeType']==='application/vnd.google-apps.shortcut') continue;
        $files[]=['id'=>$record['id'],'name'=>$record['name'],'mimeType'=>$record['mimeType'],
            'modifiedTime'=>$record['modifiedTime'],'size'=>isset($record['size'])?(string)$record['size']:null];
    }
    return ['files'=>$files,'nextPageToken'=>(string)($result['nextPageToken']??''),'folderName'=>$info['name']];
}
