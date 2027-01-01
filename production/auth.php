<?php
declare(strict_types=1);
function field(string $key):string {return is_string($_POST[$key]??null)?$_POST[$key]:'';}
function identity_email():string {
    $email=strtolower(trim(field('email')));
    if(strlen($email)>190 || !filter_var($email,FILTER_VALIDATE_EMAIL)) throw new DomainException('Revisa el correo electrónico.');
    return $email;
}
function training_portal():bool {
    global $cfg;
    return $cfg['app']==='pulso' && ($cfg['training']??false)===true;
}
/** El destino es fijo. Ningún correo, código, credencial o parámetro pasa de un host a otro. */
function check_portal(string $email):void {
    global $cfg;
    if($cfg['app']!=='pulso' || training_portal() || !str_ends_with($email,'@example.com')) return;
    if($cfg['origin']!=='https://pulso.rayogestion.com') {
        throw new DomainException('Este es el portal de clientes. Para una prueba, usa el enlace de tu invitación.');
    }
    http_response_code(422);
    $sandbox='https://pruebas-pulso.rayogestion.com';
    page('Estás en el portal de clientes',
        '<p>Para usar un perfil de prueba, abre el sitio que tiene la franja «Modo de prueba». Si es tu primera vez, activa allí la cuenta con el código de tu invitación.</p>'.
        '<div class="stack portal-options"><a class="button" rel="noreferrer" href="'.$sandbox.'/activar">Activar cuenta de prueba</a>'.
        '<a class="button secondary" rel="noreferrer" href="'.$sandbox.'/ingresar">Ya la activé. Ingresar a pruebas</a>'.
        '<a href="/ingresar">Volver al ingreso de clientes</a></div>');
}
function user_fields():string {
    return '<label>Correo electrónico<input required type="email" name="email" autocomplete="username" maxlength="190"></label>';
}
const PULSO_PRIVACY='https://cicentro.com.co/privacidad/';
const PULSO_RIGHTS=PULSO_PRIVACY.'#derechos';
const PULSO_TERMS='https://cicentro.com.co/legal/#ci-pulso';
const PULSO_PQRS='https://cicentro.com.co/pqr/';
const PULSO_ACCESS_EMAIL='liderlogistica@cicentro.com.co';
const PULSO_PRIVACY_EMAIL='lidercomercial@cicentro.com.co';
const PULSO_SCOPE='El acceso es por invitación. El historial de consumo de cada proyecto asignado depende de los registros electrónicos disponibles.';
const PULSO_DATA_USE='C.I. Centro usa tu correo para gestionar el acceso y registra cada inicio de sesión por seguridad.';
const PULSO_ACCESS_END='La baja del acceso no elimina las remisiones ni los registros de trazabilidad.';

/** Los destinos son fijos y nunca incluyen identificadores de cuenta o invitación. */
function pulso_access_notice():string {
    global $cfg;
    if($cfg['app']!=='pulso') return '';
    $text=training_portal()?'Usa solo el correo de prueba y los datos ficticios asignados.':PULSO_SCOPE.' '.PULSO_DATA_USE;
    return '<aside class="pulso-notice" aria-label="Acceso y privacidad"><p>'.h($text).'</p>'.
        '<p class="pulso-links"><a href="'.PULSO_RIGHTS.'" rel="noreferrer">Tus derechos</a>'.
        '<a href="'.PULSO_PRIVACY.'" rel="noreferrer">Privacidad</a>'.
        '<a href="'.PULSO_TERMS.'" rel="noreferrer">Condiciones de CI Pulso</a></p></aside>';
}
function pulso_access_requests():string {
    global $cfg;
    if($cfg['app']!=='pulso' || training_portal()) return '';
    return '<p class="muted">Para dar de baja tu acceso, <a href="mailto:'.PULSO_ACCESS_EMAIL.'">escribe a Logística</a>. '.h(PULSO_ACCESS_END).'</p>'.
        '<p class="muted">Para solicitar la supresión de tus datos personales, escribe a '.
        '<a href="mailto:'.PULSO_PRIVACY_EMAIL.'">'.PULSO_PRIVACY_EMAIL.'</a> o presenta una '.
        '<a href="'.PULSO_PQRS.'" rel="noreferrer">PQRS</a>. No compartas contraseñas ni códigos.</p>';
}
function access_help():string {
    global $cfg;
    if($cfg['app']==='pulso' && ($cfg['training']??false)===true)
        return '<p class="muted">Elige una contraseña exclusiva para esta demostración. Las cuentas de prueba no reciben correos.</p>';
    $team=$cfg['app']==='pulso'?'Logística':'Comercial';
    $email=$cfg['app']==='pulso'?PULSO_ACCESS_EMAIL:'lidercomercial@cicentro.com.co';
    return '<p class="muted">¿Necesitas recuperar tu acceso o pedir otra invitación? Escribe a '.$team.' en '.
        '<a href="mailto:'.$email.'">'.$email.'</a>. No envíes contraseñas ni códigos.</p>';
}
function password_fields():string {
    return '<label>Contraseña nueva<input required type="password" name="newpassword" autocomplete="new-password" minlength="15" maxlength="72"></label><small>Usa una frase de 15 caracteres o más, con al menos cinco caracteres distintos.</small><label>Repite la contraseña<input required type="password" name="repeat" autocomplete="new-password" minlength="15" maxlength="72"></label>';
}
function new_hash():string {
    $p=field('newpassword');
    if(!hash_equals($p,field('repeat'))) throw new DomainException('Las dos contraseñas nuevas deben coincidir.');
    if(strlen($p)>72) throw new DomainException('Acorta la contraseña. El límite es de 72 bytes y algunos caracteres, como las tildes, ocupan más de uno.');
    if(mb_strlen(trim($p))<15 || strpos($p,"\0")!==false || count(array_unique(str_split(strtolower($p))))<5 || $p===field('password'))
        throw new DomainException('Elige una frase nueva de al menos 15 caracteres y usa cinco o más caracteres distintos.');
    return password_hash($p,defined('PASSWORD_ARGON2ID')?PASSWORD_ARGON2ID:PASSWORD_BCRYPT,['cost'=>12]);
}
function current_user(): ?array {
    global $db;
    if(!$db || empty($_SESSION['uid'])) return null;
    if(($_SESSION['start']??0)>time()-28800 && ($_SESSION['active']??0)>time()-1800){
        $row=q('SELECT id,name,email,role,epoch FROM users WHERE id=? AND epoch=? AND enabled=1 AND password_hash IS NOT NULL',[$_SESSION['uid'],$_SESSION['epoch']])->fetch();
        if($row) {$_SESSION['active']=time();return $row;}
    }
    renew_session();return null;
}
function session_scope(): string {
    global $cfg;
    return hash_hmac('sha256',$cfg['app'].'|'.$cfg['origin'],$cfg['key']);
}
function renew_session():void {
    $_SESSION=['csrf'=>bin2hex(random_bytes(32)),'scope'=>session_scope()];
    session_regenerate_id(true);
}
// Reserva opcional del primer buzón. Este archivo privado por instalación
// nunca sustituye el código de activación, la contraseña ni el segundo factor.
function site_owner_file(): ?string {
    global $cfg;
    $file=dirname(__DIR__).'/first-owner.sha256';
    return $cfg['app']==='site' && $cfg['origin']==='https://cicentro.com.co' && is_file($file) ? $file : null;
}
function site_owner_matches(string $file,string $email): bool {
    return hash_equals(trim((string)file_get_contents($file)),hash('sha256',strtolower(trim($email))));
}
function sign_in(array $row):void {
    global $user,$cfg;
    $ref=$_SESSION['challenge']['lead_ref']??null;
    $googlePanel=$_SESSION['challenge']['google_panel']??false;
    renew_session();
    $_SESSION+=['uid'=>$row['id'],'epoch'=>$row['epoch'],'active'=>time(),'start'=>time()];
    $user=$row;
    q('UPDATE users SET last_login=NOW() WHERE id=?',[$row['id']]);
    audit('acceso.inicio',$row['id']);
    // Solo después de verificar el correo del administrador inicial. La
    // preparación es repetible y nunca habilita la sección ni la analítica.
    if ($row['role']==='admin' && ($file=site_owner_file())!==null &&
        function_exists('noticias_preparar') && site_owner_matches($file,$row['email'])) {
        try {
            noticias_preparar();
            @unlink($file);
            $_SESSION['flash']='Tu panel está listo. Revisa los borradores en la vista previa antes de publicar.';
            redirect_to(NEWS_BASE);
        } catch (Throwable $e) {
            error_log('CI inicialización de noticias: '.get_class($e));
            $_SESSION['flash']='Tu cuenta está activa. En Noticias, selecciona Preparar noticias para completar la configuración.';
        }
    }
    // La aplicación y el rol autenticado determinan el acceso a la bandeja.
    if($cfg['app']==='site' && is_string($ref) && preg_match('/\ACI-[A-F0-9]{16}\z/',$ref)
        && isset(routes()['/admin/solicitudes'])){
        redirect_to('/admin/solicitudes?ref='.$ref);
    }
    if($googlePanel && isset(routes()['/admin/inteligencia']))
        redirect_to('/admin/inteligencia?vista=visibilidad');
    redirect_to($row['role']==='cliente'?'/entregas':'/admin');
}
function login():void {
    global $cfg;
    if($_SERVER['REQUEST_METHOD']==='POST'){
        throttle('login',25);
        $email=identity_email();
        check_portal($email);
        throttle('account:'.$email,10);
        $row=q('SELECT id,role,email,epoch,password_hash FROM users WHERE email=? AND enabled=1',[$email])->fetch();
        if(training_portal() && hash_equals('00000000',field('password'))){
            http_response_code(422);
            page('Primero activa tu cuenta','<p>La contraseña inicial solo sirve para la activación. Si ya completaste ese paso, ingresa con la contraseña que creaste.</p><div class="stack portal-options"><a href="/activar" class="button">Activar cuenta de prueba</a><a href="/ingresar">Volver al ingreso</a></div>');
        }
        $valid=password_verify(field('password'),$row['password_hash']??'$2y$12$XzDFpWZRMuUGV9pyvLk7mubwlm3TRSLyHMaWF6Ou7x2nwxFwXwGZG');
        if(!$valid||empty($row['password_hash'])) throw new DomainException('No pudimos validar el acceso. Revisa los datos o activa tu cuenta si es tu primera visita.');
        if($row['role']==='cliente') sign_in($row);
        throttle('otp:'.$row['id'],4);
        $notice=$_SESSION['lead_notice']??null;
        $googlePanel=$cfg['app']==='site' && $row['role']==='admin' &&
            ($_SESSION['google_panel_until']??0)>time();
        renew_session();
        $code=(string)random_int(10000000,99999999);
        $appName=$cfg['app']==='pulso'?'CI Pulso':'Panel web de C.I. Centro';
        $help=$cfg['app']==='pulso'?'liderlogistica@cicentro.com.co':'lidercomercial@cicentro.com.co';
        if(!function_exists('mail') || !mail($row['email'],$appName.' | Verifica tu ingreso',
            "Tu código de ingreso a $appName es $code. Vence en cinco minutos. No lo compartas.\n\nSi no solicitaste este acceso, avisa a $help sin reenviar el código.","Content-Type: text/plain; charset=UTF-8"))
            throw new DomainException('No se pudo entregar el código de verificación. Vuelve a intentarlo más tarde.');
        $_SESSION['challenge']=['id'=>$row['id'],'epoch'=>$row['epoch'],'end'=>time()+300,'tries'=>0,'hash'=>hash_hmac('sha256',$code,$cfg['key'])];
        if($googlePanel) $_SESSION['challenge']['google_panel']=true;
        if($cfg['app']==='site' && ($notice['until']??0)>time()) $_SESSION['challenge']['lead_ref']=$notice['ref'];
        redirect_to('/verificar');
    }
    if(training_portal()){
        page('Ingresa a la demostración',
            '<p class="access-first">¿Primera vez? <a href="/activar">Activa tu cuenta de prueba</a></p>'.
            '<p>Si ya la activaste, usa el correo del perfil y la contraseña que creaste.</p>'.pulso_access_notice().'<form method="post" class="stack">'.csrf().user_fields().
            '<label>Contraseña personal<input type="password" required name="password" autocomplete="current-password"></label><button>Ingresar a pruebas</button></form>'.access_help());
    }
    page($cfg['app']==='pulso'?'Ingresa a CI Pulso':'Acceso al panel',
    ($cfg['app']==='pulso'?pulso_access_notice():'<p>Ingresa con tu cuenta de C.I. Centro.</p>').
    '<form method="post" class="stack">'.csrf().user_fields().'<label>Contraseña<input type="password" required name="password" autocomplete="current-password"></label><button>Ingresar</button></form><p>¿Recibiste una invitación? <a href="/activar">Activa tu cuenta</a>.</p>'.access_help());
}
function verify_code():void {
    global $cfg;
    $c=$_SESSION['challenge']??null;
    if(!$c||$c['end']<time()||$c['tries']>=5) {
        renew_session();
        $_SESSION['flash']='Ingresa de nuevo para recibir otro código de verificación.';
        redirect_to('/ingresar');
    }
    if($_SERVER['REQUEST_METHOD']==='POST'){
        $_SESSION['challenge']['tries']++;
        if(!hash_equals($c['hash'],hash_hmac('sha256',trim(field('code')),$cfg['key']))) throw new DomainException('El código no coincide.');
        $row=q('SELECT id,email,epoch,role FROM users WHERE id=? AND epoch=? AND enabled=1 AND password_hash IS NOT NULL',[$c['id'],$c['epoch']])->fetch();
        if(!$row) abort_http(403);
        sign_in($row);
    }
    page('Verifica tu ingreso','<p>Enviamos un código de ocho dígitos a tu correo. Tienes cinco minutos para usarlo.</p><form class="stack" method="post">'.csrf().'<label>Código de verificación<input required name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="8"></label><button>Verificar</button></form><a href="/ingresar">Volver al inicio de sesión</a>'.access_help());
}
function activation(bool $first):void {
    global $db;
    $file=dirname(__DIR__).'/activation.txt';
    if($first && (!is_file($file) || q('SELECT id FROM installation WHERE id=1')->fetchColumn() || q('SELECT id FROM users LIMIT 1')->fetchColumn())) abort_http(404);
    if($_SERVER['REQUEST_METHOD']==='POST'){
        throttle('activate',12);
        $email=identity_email();
        if(!$first) check_portal($email);
        $code=trim(field('code'));
        if(!$first) $code=strtolower(preg_replace('/[\s\x{200B}\x{FEFF}]+/u','',$code)??'');
        $invalid=new DomainException(training_portal()?'Verifica que el código de 48 caracteres corresponda al correo elegido y que estés usando la contraseña inicial. Si ya activaste la cuenta, ingresa con tu contraseña personal.':'La invitación no es válida o ya venció. Solicita una nueva al administrador.');
        if($first){
            $key=trim(file_get_contents($file));
            $owner=site_owner_file();
            if(strlen($key)<48 || !hash_equals($key,$code) || ($owner!==null && !site_owner_matches($owner,$email)))
                throw new DomainException('Verifica el correo asignado y el código de instalación.');
            $new=new_hash(); $db->beginTransaction();
            q('INSERT INTO installation (id) VALUES (1)');
            q("INSERT INTO users (name,email,role,password_hash) VALUES (?,?, 'admin',?)",['Administración',$email,$new]);
            audit('cuenta.inicial',$db->lastInsertId());
            $db->commit();
            @unlink($file);
        }else{
            if(!hash_equals('00000000',field('password')) || strlen($code)!==48) throw $invalid;
            $hash=hash('sha256',$code);
            $id=q('SELECT id FROM users WHERE email=? AND enabled=1 AND password_hash IS NULL AND invite_hash=? AND invite_until>NOW()',[$email,$hash])->fetchColumn();
            if(!$id) throw $invalid;
            $new=new_hash();
            $db->beginTransaction();
            $ok=q('UPDATE users SET password_hash=?,invite_hash=NULL,invite_until=NULL,epoch=epoch+1 WHERE id=? AND enabled=1 AND password_hash IS NULL AND invite_hash=? AND invite_until>NOW()',[$new,$id,$hash])->rowCount();
            if(!$ok) throw $invalid;
            audit('cuenta.activar',$id);$db->commit();
        }
        renew_session();
        $_SESSION['flash']='Cuenta activada. Ingresa con tu contraseña personal.';
        redirect_to('/ingresar');
    }
    if(!$first && training_portal()){
        page('Activa tu cuenta de prueba',
            '<p>Elige un perfil en el archivo de activaciones. Copia su correo y el código que aparece justo debajo.</p>'.pulso_access_notice().
            '<form method="post" class="stack">'.csrf().user_fields().
            '<label>Código de invitación<input name="code" required autocomplete="off" autocapitalize="none" spellcheck="false" aria-describedby="code-help"></label>'.
            '<small id="code-help">Son 48 caracteres. Cada perfil tiene su propio código de un solo uso.</small>'.
            '<label>Contraseña inicial<input name="password" required type="password" autocomplete="off"></label>'.
            '<small>Escribe la clave inicial indicada junto con la invitación.</small>'.password_fields().
            '<button>Crear mi contraseña</button></form><a href="/ingresar">Ya la activé. Ingresar a pruebas</a>'.access_help());
    }
    page($first?'Crear administrador':'Activa tu cuenta',
        ($first?(site_owner_file()?'<p>Usa el correo asignado y el código privado de instalación. Al verificar tu primer ingreso abriremos Noticias con borradores privados.</p>':''):'<p>Escribe el correo y el código de tu invitación. Ingresa la contraseña inicial y crea la que usarás en adelante.</p>'.pulso_access_notice()).
        '<form class="stack" method="post">'.csrf().user_fields().'<label>Código de '.($first?'instalación':'invitación').'<input name="code" required autocomplete="off" autocapitalize="none" spellcheck="false"></label>'.
        ($first?'':'<label>Contraseña inicial<input name="password" required type="password" autocomplete="off"></label>').password_fields().'<button>Crear mi contraseña</button></form><a href="/ingresar">Volver al ingreso</a>'.($first?'':access_help()));
}
function account():void {
    global $user;
    if($_SERVER['REQUEST_METHOD']==='POST'){
        throttle('change:'.$user['id'],6);
        $old=q('SELECT password_hash FROM users WHERE id=?',[$user['id']])->fetchColumn();
        if(!password_verify(field('password'),$old)) throw new DomainException('Verifica tu contraseña actual.');
        if(!q('UPDATE users SET password_hash=?, epoch=epoch+1 WHERE id=? AND epoch=? AND enabled=1',[new_hash(),$user['id'],$user['epoch']])->rowCount()) abort_http(403);
        audit('cuenta.cambio',$user['id']);renew_session();
        $_SESSION['flash']='Tu contraseña cambió. Vuelve a ingresar.';
        redirect_to('/ingresar');
    }
    echo '<div class="panel"><strong>'.h($user['name']).'</strong><p>'.h($user['email']).'</p>'.
        pulso_access_notice().pulso_access_requests().
        '<h2>Cambiar contraseña</h2><form method="post" class="stack">'.csrf().'<label>Contraseña actual<input required type="password" autocomplete="current-password" name="password"></label>'.password_fields().'<button>Guardar y cerrar sesiones</button></form></div>';
}
