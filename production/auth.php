<?php
declare(strict_types=1);
function field(string $key):string {return is_string($_POST[$key]??null)?$_POST[$key]:'';}
function identity_email():string {
    $email=strtolower(trim(field('email')));
    if(strlen($email)>190 || !filter_var($email,FILTER_VALIDATE_EMAIL)) throw new DomainException('Revisa el correo electrónico.');
    return $email;
}
function user_fields():string {
    return '<label>Correo electrónico<input required type="email" name="email" autocomplete="username" maxlength="190"></label>';
}
function password_fields():string {
    return '<label>Contraseña nueva<input required type="password" name="newpassword" autocomplete="new-password" minlength="15" maxlength="72"></label><small>Usa una frase personal de al menos 15 caracteres.</small><label>Repite la contraseña<input required type="password" name="repeat" autocomplete="new-password" minlength="15" maxlength="72"></label>';
}
function new_hash():string {
    $p=field('newpassword');
    if(!hash_equals($p,field('repeat')) || mb_strlen(trim($p))<15 || strlen($p)>72 ||
        strpos($p,"\0")!==false || count(array_unique(str_split(strtolower($p))))<5 || $p===field('password'))
        throw new DomainException('Revisa que ambas contraseñas coincidan y elige una frase distinta, entre 15 caracteres y 72 bytes.');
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
function sign_in(array $row):void {
    global $user;
    renew_session();
    $_SESSION+=['uid'=>$row['id'],'epoch'=>$row['epoch'],'active'=>time(),'start'=>time()];
    $user=$row;
    q('UPDATE users SET last_login=NOW() WHERE id=?',[$row['id']]);
    audit('acceso.inicio',$row['id']);
    redirect_to($row['role']==='cliente'?'/entregas':'/admin');
}
function login():void {
    global $cfg;
    if($_SERVER['REQUEST_METHOD']==='POST'){
        throttle('login',25);
        $email=identity_email();
        throttle('account:'.$email,10);
        $row=q('SELECT id,role,email,epoch,password_hash FROM users WHERE email=? AND enabled=1',[$email])->fetch();
        $valid=password_verify(field('password'),$row['password_hash']??'$2y$12$XzDFpWZRMuUGV9pyvLk7mubwlm3TRSLyHMaWF6Ou7x2nwxFwXwGZG');
        if(!$valid||empty($row['password_hash'])) throw new DomainException('No pudimos validar el acceso. Revisa los datos o activa tu cuenta si es tu primera visita.');
        if($row['role']==='cliente') sign_in($row);
        throttle('otp:'.$row['id'],4);
        renew_session();
        $code=(string)random_int(10000000,99999999);
        if(!function_exists('mail') || !mail($row['email'],'C.I. Centro | Verifica tu ingreso',
            "Tu código de ingreso es $code. Vence en cinco minutos. Si no pediste este acceso, informa al administrador.","Content-Type: text/plain; charset=UTF-8"))
            throw new DomainException('No se pudo entregar el código de verificación. Vuelve a intentarlo más tarde.');
        $_SESSION['challenge']=['id'=>$row['id'],'epoch'=>$row['epoch'],'end'=>time()+300,'tries'=>0,'hash'=>hash_hmac('sha256',$code,$cfg['key'])];
        redirect_to('/verificar');
    }
    page($cfg['app']==='pulso'?'Ingresa a CI Pulso':'Acceso al panel',
    '<p>'.($cfg['app']==='pulso'?'Consulta las entregas de combustible de tus proyectos.':'Ingresa con tu cuenta de C.I. Centro.').'</p><form method="post" class="stack">'.csrf().user_fields().'<label>Contraseña<input type="password" required name="password" autocomplete="current-password"></label><button>Ingresar</button></form><p><a href="/activar">Activar mi cuenta</a></p><p class="muted">Si necesitas restablecer tu acceso, comunícate con tu contacto en C.I. Centro.</p>');
}
function verify_code():void {
    global $cfg;
    $c=$_SESSION['challenge']??null;
    if(!$c||$c['end']<time()||$c['tries']>=5) {renew_session();redirect_to('/ingresar');}
    if($_SERVER['REQUEST_METHOD']==='POST'){
        $_SESSION['challenge']['tries']++;
        if(!hash_equals($c['hash'],hash_hmac('sha256',trim(field('code')),$cfg['key']))) throw new DomainException('El código no coincide.');
        $row=q('SELECT id,epoch,role FROM users WHERE id=? AND epoch=? AND enabled=1 AND password_hash IS NOT NULL',[$c['id'],$c['epoch']])->fetch();
        if(!$row) abort_http(403);
        sign_in($row);
    }
    page('Verifica tu ingreso','<p>Enviamos un código de ocho dígitos a tu correo. Tienes cinco minutos para usarlo.</p><form class="stack" method="post">'.csrf().'<label>Código de verificación<input required name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="8"></label><button>Verificar</button></form><a href="/ingresar">Volver al inicio de sesión</a>');
}
function activation(bool $first):void {
    global $db;
    $file=dirname(__DIR__).'/activation.txt';
    if($first && (!is_file($file) || q('SELECT id FROM installation WHERE id=1')->fetchColumn() || q('SELECT id FROM users LIMIT 1')->fetchColumn())) abort_http(404);
    if($_SERVER['REQUEST_METHOD']==='POST'){
        throttle('activate',12);
        $email=identity_email();
        $code=trim(field('code'));
        $invalid=new DomainException('La invitación no es válida o ya venció. Solicita una nueva al administrador.');
        if($first){
            $key=trim(file_get_contents($file));
            if(strlen($key)<48 || !hash_equals($key,$code)) throw $invalid;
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
    page($first?'Crear administrador':'Activa tu cuenta',
        '<form class="stack" method="post">'.csrf().user_fields().'<label>Código de '.($first?'instalación':'invitación').'<input name="code" required autocomplete="off" autocapitalize="none" spellcheck="false"></label>'.
        ($first?'':'<label>Contraseña inicial<input name="password" required type="password" autocomplete="off"></label>').password_fields().'<button>Crear mi contraseña</button></form><a href="/ingresar">Volver al ingreso</a>');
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
    echo '<div class="panel"><strong>'.h($user['name']).'</strong><p>'.h($user['email']).'</p><h2>Cambiar contraseña</h2><form method="post" class="stack">'.csrf().'<label>Contraseña actual<input required type="password" autocomplete="current-password" name="password"></label>'.password_fields().'<button>Guardar y cerrar sesiones</button></form></div>';
}
