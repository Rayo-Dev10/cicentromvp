<?php
declare(strict_types=1);

// El controlador verifica la sesión y el CSRF. El rol se comprueba de nuevo al operar.
function ci_admin_roles(): array {
    global $cfg;
    if ($cfg['app']==='pulso') return ['cliente'=>'Cliente','admin'=>'Administrador'];
    if ($cfg['app']==='site') return ['editor'=>'Editor','publicador'=>'Publicador','comercial'=>'Comercial','admin'=>'Administrador'];
    throw new DomainException('Aplicación no configurada.');
}

function ci_user_email($v): string {
    if (!is_string($v) || strlen($v)>190 || preg_match('/[\x00-\x1F\x7F,;<>"]/', $v)
        || !filter_var(trim($v), FILTER_VALIDATE_EMAIL)) {
        throw new DomainException('Escribe una sola dirección de correo válida.');
    }
    return strtolower(trim($v));
}

function ci_users_link(): string {
    global $cfg;
    $origin=rtrim((string)($cfg['origin']??''),'/');
    if (!preg_match('~\Ahttps://[a-z0-9.-]+(?::[0-9]+)?\z~i',$origin)
        || !filter_var($origin,FILTER_VALIDATE_URL)) {
        throw new DomainException('Configura la dirección HTTPS de la aplicación antes de invitar.');
    }
    return $origin.'/activar';
}

/** El secreto pertenece exclusivamente al mensaje de correo. Nunca se guarda en sesión. */
function ci_user_send(int $id,string $email,string $url,string $code): string {
    global $db,$cfg;
    $pulso=$cfg['app']==='pulso';
    $brand=$pulso?'CI Pulso':'Panel web de C.I. Centro';
    $help=$pulso?'Logística en '.PULSO_ACCESS_EMAIL:'Comercial en lidercomercial@cicentro.com.co';
    $notice=$pulso
        ? PULSO_SCOPE.' '.PULSO_DATA_USE."\n"
          .'Tus derechos: '.PULSO_RIGHTS."\n"
          .'Privacidad: '.PULSO_PRIVACY."\n"
          .'Condiciones de CI Pulso: '.PULSO_TERMS."\n\n"
        : '';
    $body="Te invitamos a activar tu cuenta en $brand. Tienes 24 horas para usar el código de esta invitación.\n\n"
        .$notice
        ."1. Abre el formulario de activación en esta dirección.\n$url\n\n"
        ."2. Escribe el correo donde recibiste esta invitación y pega el código completo.\n\n$code\n\n"
        ."3. Ingresa la contraseña inicial que te entregaron por separado. Elige una contraseña personal de al menos 15 caracteres y repítela.\n\n"
        ."4. Una vez activada la cuenta, ingresa con tu correo y tu nueva contraseña.\n\n"
        ."Si te falta la contraseña inicial, el código venció o no esperabas esta invitación, escribe a $help. "
        ."No reenvíes este mensaje ni compartas códigos o contraseñas.";
    if($pulso) {
        $body.="\n\nPara dar de baja tu acceso, escribe a ".PULSO_ACCESS_EMAIL.'. '.PULSO_ACCESS_END
            ."\nPara solicitar la supresión de tus datos personales, escribe a ".PULSO_PRIVACY_EMAIL
            .' o presenta una PQRS en '.PULSO_PQRS;
    }
    try {
        $sent=function_exists('mail') && @mail($email,$brand.' | Activar cuenta',$body,
            "MIME-Version: 1.0\r\nContent-Type: text/plain; charset=UTF-8\r\nContent-Transfer-Encoding: 8bit");
    } catch (Throwable $e) {
        $sent=false;
    }
    // No mantener bloqueos de MySQL durante mail(). Si llega otro envío no anular su código.
    $db->beginTransaction();
    try {
        if (!$sent) q('UPDATE users SET invite_hash=NULL,invite_until=NULL WHERE id=? AND invite_hash=?',[$id,hash('sha256',$code)]);
        audit($sent?'usuarios.correo_aceptado':'usuarios.correo_fallido','usuario/'.$id);
        $db->commit();
    } catch (Throwable $e) {
        if ($db->inTransaction()) $db->rollBack();
        throw $e;
    }
    return $sent
        ? 'El servidor de correo aceptó la invitación. La persona debe activarla en las próximas 24 horas.'
        : 'La cuenta quedó pendiente de activación. Falló el envío del correo. Revisa el servicio de correo y usa «Renovar invitación».';
}

function ci_user_update(array $roles): string {
    global $db,$user;
    $action=$_POST['action']??'';
    if (!in_array($action,['create','renew','disable','enable','revoke'],true)) {
        throw new DomainException('Acción de usuario no válida.');
    }
    $send=$action==='create'||$action==='renew';
    $actor=(int)$user['id'];
    $id=0;
    $message='';
    if ($action==='create') {
        $email=ci_user_email($_POST['email']??null);
        $name=$_POST['name']??'';
        $role=$_POST['role']??'';
        if (!is_string($name) || !preg_match('//u',$name) || preg_match('/[\p{Cc}\p{Cf}]/u',$name)
            || preg_match('/^\s*$/u',$name) || mb_strlen($name,'UTF-8')>120) {
            throw new DomainException('Escribe un nombre de hasta 120 caracteres.');
        }
        if (!is_string($role) || !isset($roles[$role])) throw new DomainException('Selecciona un rol disponible en esta aplicación.');
    } else {
        $raw=$_POST['user_id']??'';
        if (!is_string($raw) || !preg_match('/^[1-9]\d{0,18}$/D',$raw) || (string)(int)$raw!==$raw) {
            throw new DomainException('Usuario no válido.');
        }
        $id=(int)$raw;
        if ($id===$actor) throw new DomainException('Utiliza Mi cuenta para administrar tu propio acceso.');
        if (isset($_POST['role'])||isset($_POST['email'])||isset($_POST['name'])) {
            throw new DomainException('Esta acción no permite cambiar nombre, correo o rol.');
        }
    }
    if ($send) {
        if (($_POST['confirm_mail']??'')!=='1') throw new DomainException('Confirma el envío de la invitación.');
        $url=ci_users_link();
        $code=bin2hex(random_bytes(24));
        $hash=hash('sha256',$code);
    }
    $db->beginTransaction();
    try {
        // Serializa las modificaciones de administradores para conservar al menos uno activo.
        $admins=q("SELECT id,epoch,(password_hash IS NOT NULL) AS activated FROM users WHERE role='admin' AND enabled=1 ORDER BY id FOR UPDATE")->fetchAll();
        $current=false;$otherActive=false;
        foreach ($admins as $admin) {
            if ((int)$admin['id']===$actor && (!isset($user['epoch']) || (int)$user['epoch']===(int)$admin['epoch'])) $current=true;
            if ((int)$admin['id']!==$id && (int)$admin['activated']===1) $otherActive=true;
        }
        if (!$current) throw new DomainException('La sesión cambió. Vuelve a iniciar sesión.');
        if ($action==='create') {
            q('INSERT INTO users(email,name,role,invite_hash,invite_until) VALUES(?,?,?,?,DATE_ADD(NOW(),INTERVAL 24 HOUR))',
              [$email,trim($name),$role,$hash]);
            $id=(int)$db->lastInsertId();
        } else {
            $target=q('SELECT id,email,role,enabled,epoch FROM users WHERE id=? FOR UPDATE',[$id])->fetch();
            if (!$target || !isset($roles[$target['role']])) throw new DomainException('Usuario no disponible en esta aplicación.');
            if (isset($_POST['revision']) && (string)$target['epoch']!==$_POST['revision']) {
                throw new DomainException('El estado cambió desde que abriste la página. Actualiza la lista.');
            }
            if ($action==='enable' ? (bool)$target['enabled'] : !(bool)$target['enabled']) {
                throw new DomainException('La acción no corresponde al estado de la cuenta.');
            }
            if ($target['role']==='admin' && in_array($action,['disable','renew'],true) && !$otherActive) {
                throw new DomainException('Debe quedar un administrador activo con acceso.');
            }
            if ($action==='renew') {
                $email=ci_user_email($target['email']);
                q('UPDATE users SET password_hash=NULL,invite_hash=?,invite_until=DATE_ADD(NOW(),INTERVAL 24 HOUR),epoch=epoch+1 WHERE id=?',[$hash,$id]);
            } elseif ($action==='revoke') {
                q('UPDATE users SET epoch=epoch+1 WHERE id=?',[$id]);
                $message='Se cerraron las sesiones del usuario. Su contraseña sigue vigente.';
            } else {
                $enable=$action==='enable';
                q('UPDATE users SET enabled=?,epoch=epoch+1,invite_hash=NULL,invite_until=NULL WHERE id=?',[$enable?1:0,$id]);
                $message=$enable?'Cuenta reactivada. Si falta completar la activación, renueva su invitación.':'Cuenta inhabilitada. Se cerraron sus sesiones y se anuló cualquier invitación.';
            }
        }
        $events=['create'=>'alta','renew'=>'reinicio','revoke'=>'cerrar_sesiones','enable'=>'reactivar','disable'=>'inhabilitar'];
        audit('usuarios.'.$events[$action],'usuario/'.$id);
        $db->commit();
    } catch (Throwable $e) {
        if ($db->inTransaction()) $db->rollBack();
        if ($e instanceof PDOException && (int)($e->errorInfo[1]??0)===1062) {
            throw new DomainException('El correo ya está registrado. Busca la cuenta y renueva su invitación si corresponde.');
        }
        throw $e;
    }
    return $send?ci_user_send($id,$email,$url,$code):$message;
}

function ci_admin_filter(string $key,int $limit=120): string {
    $raw=$_GET[$key]??'';
    if (!is_string($raw) || !preg_match('//u',$raw) || mb_strlen($raw,'UTF-8')>$limit || preg_match('/[\p{Cc}\p{Cf}]/u',$raw)) abort_http(400);
    return trim($raw);
}

function ci_admin_pager(string $url,array $filters,int $current,int $pages): void {
    if ($pages<2) return;
    echo '<nav class="row" aria-label="Páginas">';
    if ($current>1) echo '<a href="'.h($url.'?'.http_build_query($filters+['pagina'=>$current-1])).'">Anterior</a>';
    echo '<span>Página '.$current.' de '.$pages.'</span>';
    if ($current<$pages) echo '<a href="'.h($url.'?'.http_build_query($filters+['pagina'=>$current+1])).'">Siguiente</a>';
    echo '</nav>';
}

function users_admin(): void {
    global $user,$cfg;
    if (($user['role']??'')!=='admin') abort_http(403);
    $roles=ci_admin_roles();
    $base='/admin/usuarios';
    $search=ci_admin_filter('buscar');
    $error='';
    if ($_SERVER['REQUEST_METHOD']==='POST') {
        try {
            $_SESSION['flash']=ci_user_update($roles);
            redirect_to($base);
        } catch (DomainException $e) {
            audit('usuarios.accion_rechazada','panel');
            $error=$e->getMessage();
        }
    }
    $where=' WHERE role IN ('.implode(',',array_fill(0,count($roles),'?')).')';
    $args=array_keys($roles);
    if ($search!=='') {
        $where.=' AND (INSTR(name,?)>0 OR INSTR(email,?)>0)';
        array_push($args,$search,$search);
    }
    $count=(int)q('SELECT COUNT(*) FROM users'.$where,$args)->fetchColumn();
    $pages=max(1,(int)ceil($count/20));
    $page=min($pages,max(1,(int)ci_admin_filter('pagina',8)));
    $rows=q("SELECT id,name,email,role,enabled,epoch,last_login,invite_until,
        CASE WHEN enabled=0 THEN 'Inhabilitada' WHEN password_hash IS NOT NULL THEN 'Activa'
        WHEN invite_until > NOW() THEN 'Invitación vigente' WHEN invite_until IS NOT NULL THEN 'Invitación vencida'
        ELSE 'Falta invitar' END AS estado FROM users".$where.' ORDER BY id DESC LIMIT 20 OFFSET '.(($page-1)*20),$args)->fetchAll();
    if ($error!=='') echo '<p role="alert" class="notice">'.h($error).'</p>';
    ?>
    <section class="panel">
      <h2>Invitar a una persona</h2>
      <p>El código dura 24 horas y llega únicamente al correo registrado. Entrega la clave inicial por un canal separado.</p>
      <?php if ($cfg['app']==='pulso'): ?><p class="muted">Asigna cada proyecto en <a href="/admin/datos">Proyectos y entregas</a> después de crear la cuenta.</p><?php endif; ?>
      <?=pulso_access_notice()?>
      <form method="post" action="/admin/usuarios">
        <?=csrf()?><input type="hidden" name="action" value="create">
        <div class="grid">
          <label>Nombre completo <input name="name" required maxlength="120" autocomplete="off"></label>
          <label>Correo <input type="email" name="email" required maxlength="190" autocomplete="off"></label>
          <label>Rol <select name="role" required><option value="">Elige el rol</option>
          <?php foreach ($roles as $key=>$label): ?><option value="<?=h($key)?>"><?=h($label)?></option><?php endforeach;?>
          </select></label>
        </div>
        <label><input type="checkbox" name="confirm_mail" value="1" required> Confirmo el destinatario y autorizo el envío.</label>
        <button class="button">Crear cuenta y enviar invitación</button>
      </form>
    </section>
    <section class="panel"><h2>Cuentas registradas</h2>
      <form method="get" class="row" action="/admin/usuarios">
        <label>Nombre o correo <input type="search" name="buscar" maxlength="120" value="<?=h($search)?>"></label>
        <button class="button secondary">Buscar</button><?php if ($search!==''):?><a href="/admin/usuarios">Ver todas</a><?php endif;?>
      </form>
      <p class="muted"><?=$count?> cuentas · Hora de Colombia</p>
      <div class="table-scroll" role="region" aria-label="Cuentas" tabindex="0"><table>
        <thead><tr><th>Usuario</th><th>Rol</th><th>Estado</th><th>Último ingreso</th><th>Acciones</th></tr></thead>
        <tbody>
        <?php foreach ($rows as $r):
          $controls=csrf().'<input type="hidden" name="user_id" value="'.(int)$r['id'].'"><input type="hidden" name="revision" value="'.(int)$r['epoch'].'">';?>
          <tr><td><?=h($r['name'])?><br><?=h($r['email'])?></td><td><?=h($roles[$r['role']])?></td>
          <td><?=h($r['estado'])?><?php if ($r['estado']==='Invitación vigente'):?><br>Vence <?=h($r['invite_until'])?><?php endif;?></td>
          <td><?=h($r['last_login']?:'Sin ingresos')?></td>
          <td><?php if ((int)$r['id']===(int)$user['id']):?><a href="/cuenta">Mi cuenta</a>
          <?php elseif (!$r['enabled']):?>
            <form method="post" action="/admin/usuarios"><?=$controls?><button class="button secondary" name="action" value="enable">Reactivar</button></form>
          <?php else:?>
            <details><summary>Gestionar acceso</summary>
              <form method="post" action="/admin/usuarios" class="row"><?=$controls?>
                <button class="button secondary" name="action" value="revoke">Cerrar sesiones</button>
                <button class="button secondary" name="action" value="disable">Inhabilitar</button>
              </form>
              <form method="post" action="/admin/usuarios"><?=$controls?>
                <p>Renovar anula la contraseña y los códigos anteriores, y cierra las sesiones. La persona debe activar su cuenta otra vez.</p>
                <label><input type="checkbox" name="confirm_mail" value="1" required> Autorizar el reinicio y enviar al correo registrado.</label>
                <button class="button" name="action" value="renew">Renovar invitación</button>
              </form>
            </details>
          <?php endif;?></td></tr>
        <?php endforeach;?>
        </tbody></table></div>
        <?php if (!$count):?><p>No se encontraron cuentas con este filtro.</p><?php endif;?>
    </section>
    <?php
    ci_admin_pager($base,['buscar'=>$search],$page,$pages);
}

// Las etiquetas son solo para consulta. Se conserva la clave original en el historial.
const CI_ACTIVITY_LABELS = [
    'acceso.inicio'=>'Inicio de sesión',
    'acceso.salida'=>'Cierre de sesión',
    'cuenta.inicial'=>'Creación de la primera cuenta de administración',
    'cuenta.activar'=>'Activación de cuenta',
    'cuenta.cambio'=>'Cambio de contraseña',
    'usuarios.alta'=>'Creación de cuenta',
    'usuarios.reinicio'=>'Renovación de invitación y reinicio de acceso',
    'usuarios.cerrar_sesiones'=>'Cierre de todas las sesiones de la cuenta',
    'usuarios.reactivar'=>'Reactivación de cuenta',
    'usuarios.inhabilitar'=>'Inhabilitación de cuenta',
    'usuarios.correo_aceptado'=>'Invitación aceptada por el servidor de correo',
    'usuarios.correo_fallido'=>'Error al enviar la invitación',
    'usuarios.accion_rechazada'=>'Acción de administración de usuarios rechazada',
    'contenido.modules'=>'Cambio de secciones en el borrador',
    'contenido.page'=>'Edición de página en el borrador',
    'contenido.discard'=>'Borrador compartido descartado',
    'contenido.revert'=>'Borrador retirado al volver al contenido publicado',
    'contenido.publish'=>'Publicación del borrador',
    'contenido.rollback'=>'Restauración de una versión publicada',
    'solicitudes.exportar'=>'Solicitud de exportación comercial a CSV',
    'solicitudes.recibida'=>'Solicitud marcada como recibida',
    'solicitudes.viabilidad'=>'Solicitud en evaluación',
    'solicitudes.en_gestion'=>'Solicitud en gestión',
    'solicitudes.propuesta'=>'Solicitud marcada con propuesta enviada',
    'solicitudes.ganada'=>'Solicitud marcada como ganada',
    'solicitudes.descartada'=>'Solicitud descartada',
    'pulso.client.created'=>'Creación de empresa cliente',
    'pulso.project.created'=>'Creación de proyecto',
    'pulso.access.read'=>'Permiso de solo consulta del proyecto',
    'pulso.access.export'=>'Permiso de consulta y exportación del proyecto',
    'pulso.access.revoked'=>'Retiro del acceso al proyecto',
    'pulso.batch.review'=>'Revisión del lote importado',
    'pulso.batch.publish'=>'Publicación de un lote de entregas',
    'pulso.batch.withdraw'=>'Retiro del lote publicado',
    'pulso.batch.restore'=>'Restauración de un lote anterior',
    'pulso.meter.enable'=>'Lecturas habilitadas para el proyecto',
    'pulso.meter.disable'=>'Lecturas ocultas para el proyecto',
    'pulso.meter.reset'=>'Lecturas ocultas por cambio de lote',
    'entregas.solicitud_csv'=>'Solicitud de exportación de entregas a CSV',
    'entregas.csv_generado'=>'Archivo CSV de entregas generado'
];

function activity_admin(): void {
    global $user;
    if (($user['role']??'')!=='admin') abort_http(403);
    if ($_SERVER['REQUEST_METHOD']!=='GET') abort_http(405);
    $event=ci_admin_filter('evento');
    $who=ci_admin_filter('persona');
    $where=' FROM audit_events e LEFT JOIN users u ON u.id=e.actor_id WHERE 1=1';
    $args=[];
    if ($event!=='') {
        $where.=' AND (INSTR(e.action_key,?)>0';
        $args[]=$event;
        $keys=[];
        foreach (CI_ACTIVITY_LABELS as $key=>$label) {
            if (mb_stripos($label,$event,0,'UTF-8')!==false) $keys[]=$key;
        }
        if ($keys) {
            $where.=' OR e.action_key IN ('.implode(',',array_fill(0,count($keys),'?')).')';
            array_push($args,...$keys);
        }
        $where.=')';
    }
    if ($who!=='') {$where.=' AND INSTR(u.name,?)>0'; $args[]=$who;}
    $count=(int)q('SELECT COUNT(*)'.$where,$args)->fetchColumn();
    $pages=max(1,(int)ceil($count/50));
    $current=min($pages,max(1,(int)ci_admin_filter('pagina',8)));
    $rows=q('SELECT e.created_at,e.action_key,e.target,e.actor_id,u.name'.$where.' ORDER BY e.id DESC LIMIT 50 OFFSET '.(($current-1)*50),$args)->fetchAll();
    ?>
    <section class="panel">
      <form method="get" class="row" action="/admin/actividad">
        <label>Acción o código <input name="evento" maxlength="120" value="<?=h($event)?>"></label>
        <label>Nombre de usuario <input name="persona" maxlength="120" value="<?=h($who)?>"></label>
        <button class="button">Filtrar</button><a href="/admin/actividad">Quitar filtros</a>
      </form>
      <p class="muted"><?=$count?> eventos · Hora de Colombia</p>
      <div class="table-scroll" role="region" aria-label="Historial de actividad" tabindex="0">
        <table><thead><tr><th>Fecha y hora</th><th>Responsable</th><th>Acción</th><th>Registro afectado</th></tr></thead>
        <tbody><?php foreach($rows as $r):?><tr><td><?=h($r['created_at'])?></td>
          <td><?=h($r['name']??($r['actor_id']?'Cuenta '.$r['actor_id']:'Sistema'))?></td>
          <td><?php if (isset(CI_ACTIVITY_LABELS[$r['action_key']])):?>
            <?=h(CI_ACTIVITY_LABELS[$r['action_key']])?><br>
          <?php endif;?><code><?=h($r['action_key'])?></code></td><td><?=h($r['target'])?></td></tr><?php endforeach;?></tbody></table>
      </div>
      <?php if (!$count):?><p>No se encontraron eventos con estos filtros.</p><?php endif;?>
    </section>
    <?php
    ci_admin_pager('/admin/actividad',['evento'=>$event,'persona'=>$who],$current,$pages);
}
