<?php
declare(strict_types=1);
ini_set('display_errors','0');
$path=explode('?',$_SERVER['REQUEST_URI']??'/',2)[0];
if(PHP_SAPI==='cli-server' && preg_match('~^/assets/[\w/-]+\.[a-z0-9]+$~D',$path) && is_file(__DIR__.$path)) return false;
$app=dirname(__DIR__).'/app';
require $app.'/layout.php';
set_exception_handler(static function(Throwable $e){
    global $db;
    if($db && $db->inTransaction()) $db->rollBack();
    while(ob_get_level()>0) ob_end_clean();
    error_log('CIC '.get_class($e).' in '.basename($e->getFile()).':'.$e->getLine().' code='.(int)$e->getCode());
    abort_http(503);
});
header('X-Content-Type-Options: nosniff');
header('Referrer-Policy: same-origin');
header('Permissions-Policy: camera=(), microphone=(), geolocation=()');
header('X-Frame-Options: DENY');
header("Content-Security-Policy: default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; img-src 'self' data:");
header('Cache-Control: private, no-store');
if(!preg_match('~^/(?:[a-zA-Z0-9_.-]+/)*[a-zA-Z0-9_.-]*$~D',$path)||strpos($path,'..')!==false) abort_http(404);
if(!in_array($_SERVER['REQUEST_METHOD'],['POST','GET','HEAD'],true)) abort_http(405);
require $app.'/db.php';
$local=PHP_SAPI==='cli-server' && in_array($_SERVER['SERVER_NAME'],['127.0.0.1','localhost'],true);
if(!$local && ($cfg['origin']!=='https://'.strtolower($_SERVER['HTTP_HOST']??''))) abort_http(404);
if(!$local && (empty($_SERVER['HTTPS']) || $_SERVER['HTTPS']==='off') && ($_SERVER['HTTP_X_FORWARDED_PROTO']??'')!=='https'){
    header('Location: '.$cfg['origin'].$path,true,308); exit;
}
if(!$local) header('Strict-Transport-Security: max-age=86400');
$pulso=$cfg['app']==='pulso';
$private=$pulso || preg_match('~^/(?:admin|ingresar|activar|verificar|cuenta|salir|inicializar|api)(/|$)~',$path);
if(!$cfg['indexed'] || $private) header('X-Robots-Tag: noindex, nofollow, noarchive');
if(!$local && PHP_VERSION_ID<80400) { $db=null; if($private) abort_http(503); }
if($pulso && $path==='/robots.txt'){header('Content-Type: text/plain');exit("User-agent: *\nDisallow: /\n");}
$user=null;
require $app.'/auth.php';
session_name(($local?'':'__Host-').($pulso?'ciPulso':'ciCentro'));
if(!$pulso){
    require_once $app.'/analitica.php';
    require_once $app.'/mapa.php';
    if($path==='/api/mapa') mapa_api();
    if($path==='/api/analitica') analitica_api();
    if($path==='/api/analitica/informe') analitica_informe();
}
if($private||isset($_COOKIE[session_name()])){
    $sessions=dirname(__DIR__).'/sessions';
    if(!is_dir($sessions) && !@mkdir($sessions,0700) && !is_dir($sessions)) abort_http(503);
    session_save_path($sessions);
    ini_set('session.use_strict_mode','1');
    ini_set('session.use_only_cookies','1');
    session_set_cookie_params(['path'=>'/','secure'=>!$local,'httponly'=>true,'samesite'=>'Lax']);
    session_cache_limiter('');
    if(!session_start()) abort_http(503);
    if(!hash_equals(session_scope(),$_SESSION['scope']??'')){
        if($_SESSION) session_regenerate_id(false);
        $_SESSION=['scope'=>session_scope(),'csrf'=>bin2hex(random_bytes(32))];
    }
    $user=current_user();
    if($user && !in_array($user['role'],$pulso?['admin','cliente']:['admin','comercial','editor','publicador'],true)){
        renew_session();abort_http(403);
    }
}
if(!$pulso){
    require $app.'/cms.php';
    require $app.'/noticias.php';
    if(!empty($cfg['local_pqr']) && in_array($path,['/pqr','/pqr/','/pqr/enviar.php'],true)){
        require $app.'/pqrs.php';pqrs_channel($path);
    }
    if(!$private) cms_public($path);
    if($path==='/api/solicitudes'){
        if(!$db) abort_http(503);
        require $app.'/leads.php';leads_api();exit;
    }
}
if(!$db) abort_http(503);
if(!$pulso && $path==='/admin/inteligencia/google/retorno'){
    header('Referrer-Policy: no-referrer');
    if(!$user) redirect_to('/ingresar');
    require_once $app.'/search_console.php';
    if(is_string($_GET['state']??null) && strlen($_GET['state'])===46 && str_starts_with($_GET['state'],'ev_')){
        require_once $app.'/ev_drive.php';
        ev_drive_callback();
    }
    gsc_oauth_callback();
}
$path=rtrim($path,'/')?:'/';
$post=$_SERVER['REQUEST_METHOD']==='POST';
if($post && (!hash_equals($_SESSION['csrf'],field('_csrf')) || (!$local && isset($_SERVER['HTTP_ORIGIN']) && $_SERVER['HTTP_ORIGIN']!==$cfg['origin']))) abort_http(403);
if($path==='/salir'){
    if(!$post) abort_http(405);
    if($user) audit('acceso.salida',$user['id']);
    $_SESSION=[];session_destroy();
    setcookie(session_name(),'',time()-3600,'/','',!$local,true);
    redirect_to('/ingresar');
}
if($path==='/' && $pulso) redirect_to(!$user?'/ingresar':($user['role']==='admin'?'/admin':'/entregas'));
ob_start();
try{
    if(in_array($path,['/ingresar','/activar','/verificar','/inicializar'],true)){
        if($user) redirect_to($user['role']==='cliente'?'/entregas':'/admin');
        if($path==='/ingresar') login();
        if($path==='/verificar') verify_code();
        activation($path==='/inicializar');
    }
    if(!$user){
        // Un aviso comercial solo puede recordar un identificador, nunca una URL.
        if(!$pulso && $_SERVER['REQUEST_METHOD']==='GET'){
            unset($_SESSION['lead_notice'],$_SESSION['google_panel_until']);
            // Guardamos una intención temporal, sin conservar parámetros de terceros.
            if ($path==='/admin/inteligencia' && ($_GET['vista']??'')==='visibilidad' && an_site())
                $_SESSION['google_panel_until']=time()+900;
            $ref=$_GET['ref']??null;
            if($path==='/admin/solicitudes' && is_string($ref) && preg_match('/\ACI-[A-F0-9]{16}\z/',$ref)){
                $_SESSION['lead_notice']=['ref'=>$ref,'until'=>time()+900];
            }
        }
        redirect_to('/ingresar');
    }
    $links=routes();
    if($path==='/admin' && $user['role']!=='cliente') redirect_to($pulso?'/admin/datos':array_key_first($links));
    if(!isset($links[$path])) abort_http(403);
    if($path==='/entregas'){
        if($post) abort_http(405);
        $admin=$user['role']==='admin';
        $select=$admin?'1':'g.can_export';
        $join=$admin?'':' JOIN grants_project g ON g.project_id=p.id AND g.user_id=? ';
        $projects=q("SELECT p.id,p.name,c.name AS client_name,$select AS can_export FROM projects p JOIN clients c ON c.id=p.client_id $join
            WHERE EXISTS (SELECT 1 FROM batches b WHERE b.project_id=p.id AND b.status='published') ORDER BY c.name,p.name",
            $admin?[]:[$user['id']])->fetchAll();
        if(isset($_GET['csv'])) audit('entregas.solicitud_csv',$user['id']);
        session_write_close();
        require $app.'/pulso/dashboard.php';exit;
    }
    switch($path){
        case '/admin/datos': require $app.'/import.php';require $app.'/management.php';pulso_admin();break;
        case '/admin/usuarios': require $app.'/users.php';users_admin();break;
        case '/admin/actividad': require $app.'/users.php';activity_admin();break;
        case '/admin/solicitudes': require $app.'/leads.php';leads_admin();break;
        case '/admin/noticias': noticias_admin();break;
        case '/admin/inteligencia': require $app.'/inteligencia.php';ic_admin();break;
        case '/admin/evidencias': require_once $app.'/evidencias.php';ev_admin();break;
        case '/admin/analitica': analitica_admin();break;
        case '/admin/contenido': cms_admin();break;
        case '/cuenta': account();break;
        default:abort_http(404);
    }
    page($links[$path],ob_get_clean());
}catch(DomainException $e){
    if($db->inTransaction()) $db->rollBack();
    ob_clean();http_response_code($e->getCode()===429?429:422);
    $access=in_array($path,['/ingresar','/activar','/verificar'],true);
    $other=$access && training_portal() ? ($path==='/ingresar'?'<p><a href="/activar">Activar cuenta de prueba</a></p>':'<p><a href="/ingresar">Ingresar con mi contraseña personal</a></p>') : '';
    page($access?'Revisa tus datos de acceso':'Revisa la solicitud',
        '<p><a href="'.h($path).'">Volver e intentarlo de nuevo</a></p>'.$other.($access?access_help():''),$e->getMessage());
}
