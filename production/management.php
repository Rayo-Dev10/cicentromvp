<?php
declare(strict_types=1);
require_once __DIR__.'/import.php';

/**
 * Administración privada de CI Pulso. El controlador valida sesión, rol y token
 * CSRF antes de gestionar un POST. Ningún GET cambia permisos o publica lotes.
 */
function pa_id($input, bool $zero = false): int
{
    if (!is_string($input) && !is_int($input)) throw new DomainException('Falta la selección.');
    $value = filter_var($input, FILTER_VALIDATE_INT, ['options'=>['min_range'=>$zero?0:1]]);
    if ($value === false) throw new DomainException('Seleccione una opción válida.');
    return (int)$value;
}

function pa_name(): string
{
    $value = $_POST['name']??null;
    if (!is_string($value) || preg_match('/[\p{Cc}\p{Cf}]/u',$value)) {
        throw new DomainException('Revise el nombre.');
    }
    $name = preg_replace('/\s+/u',' ',trim($value));
    if (!$name || !preg_match('/\A[^=+@\s-].{0,149}\z/u',$name)) {
        throw new DomainException('Escriba un nombre válido de hasta 150 caracteres.');
    }
    return $name;
}

function pa_create(bool $project): void
{
    $name = pa_name();
    try {
        if ($project) {
            $client = pa_id($_POST['client_id']??null);
            if (!q('SELECT id FROM clients WHERE id=? FOR UPDATE',[$client])->fetchColumn()) {
                throw new DomainException('No se encontró la empresa.');
            }
            q('INSERT INTO projects(client_id,name) VALUES(?,?)',[$client,$name]);
        } else {
            q('INSERT INTO clients(name) VALUES(?)',[$name]);
        }
    } catch (PDOException $e) {
        if ((int)($e->errorInfo[1]??0)===1062) {
            throw new DomainException($project?'Ese proyecto ya existe para la empresa.':'Esa empresa ya existe.');
        }
        throw $e;
    }
    global $db;
    audit($project?'pulso.project.created':'pulso.client.created',(string)$db->lastInsertId());
}

function pa_access(string $action): void
{
    $uid = pa_id($_POST['user_id']??null);
    $pid = pa_id($_POST['project_id']??null);
    $mode = $_POST['permission']??'';
    if ($action==='grant' && !in_array($mode,['read','export'],true)) {
        throw new DomainException('Elija el permiso del usuario.');
    }
    $project = q('SELECT client_id FROM projects WHERE id=? FOR UPDATE',[$pid])->fetchColumn();
    if (!$project) throw new DomainException('El proyecto no está disponible.');
    // No se pueden cruzar dos asignaciones simultáneas de empresas diferentes.
    $member = q('SELECT id FROM users WHERE id=? AND role=? FOR UPDATE',[$uid,'cliente'])->fetchColumn();
    if (!$member) throw new DomainException('Seleccione una cuenta de cliente.');
    $grants = q('SELECT p.client_id,g.project_id,g.can_export FROM grants_project g
        JOIN projects p ON p.id=g.project_id WHERE g.user_id=? FOR UPDATE',[$uid])->fetchAll();
    $current = null;
    foreach ($grants as $grant) {
        if ($action==='grant' && (int)$grant['client_id']!==(int)$project) {
            throw new DomainException('La cuenta ya está vinculada a otra empresa. Revise sus permisos antes de continuar.');
        }
        if ((int)$grant['project_id']===$pid) $current=(int)$grant['can_export'];
    }
    if ($action==='revoke') {
        if ($current===null) throw new DomainException('Ese acceso ya se retiró.');
        q('DELETE FROM grants_project WHERE user_id=? AND project_id=?',[$uid,$pid]);
        $event='pulso.access.revoked';
    } else {
        $export = $mode==='export'?1:0;
        if ($current===$export) throw new DomainException('La cuenta ya tiene ese permiso.');
        if ($current===null) {
            q('INSERT INTO grants_project(user_id,project_id,can_export) VALUES(?,?,?)',[$uid,$pid,$export]);
        } else {
            q('UPDATE grants_project SET can_export=? WHERE user_id=? AND project_id=?',[$export,$uid,$pid]);
        }
        $event = $export ? 'pulso.access.export' : 'pulso.access.read';
    }
    q('UPDATE users SET epoch=epoch+1 WHERE id=?',[$uid]);
    audit($event,'user:'.$uid.'/project:'.$pid);
}

function pa_totals(int $batch): array
{
    return q("SELECT COUNT(*) AS rows_n, COALESCE(SUM(gallons),0) AS gallons,
          COUNT(DISTINCT delivered_on,remision) AS docs,
          MIN(delivered_on) AS start_at,MAX(delivered_on) AS end_at,
          COUNT(*)-COUNT(delivered_time) AS no_time,
          SUM(CASE WHEN gallons IS NULL OR gallons<=0
              OR source_ref IS NULL OR source_ref NOT REGEXP '[^[:space:]]'
              OR destination IS NULL OR destination NOT REGEXP '[^[:space:]]'
              OR remision IS NULL OR remision NOT REGEXP '[^[:space:]]'
              OR receipt IS NULL OR CAST(receipt AS BINARY)<>CAST(remision AS BINARY)
              OR delivered_on IS NULL OR YEAR(delivered_on)<1000 OR MONTH(delivered_on)=0 OR DAY(delivered_on)=0
              OR delivered_time IS NULL OR delivered_time NOT BETWEEN '00:00:00' AND '23:59:59'
              THEN 1 ELSE 0 END) AS invalid_n
          FROM deliveries WHERE batch_id=?",[$batch])->fetch();
}

// Compara entregas, no filas de Excel. Reimportar el acumulado cambia los
// identificadores de origen. El control no depende del orden ni de los totales netos.
function pa_compare_batch(int $proposed, int $current): array
{
    $rows = static function (int $batch): Generator {
        $stmt = q('SELECT delivered_on,delivered_time,destination,remision,
            CAST(gallons * 1000 AS SIGNED) FROM deliveries WHERE batch_id=? ORDER BY id',[$batch]);
        while ($row=$stmt->fetch(PDO::FETCH_NUM)) yield $row;
    };
    $next=[]; $docs=[]; $days=[];
    $change=['duplicate'=>false,'missing'=>0,'reduced'=>0,'lost_mills'=>0,
             'days'=>0,'docs'=>0,'affected'=>0,'examples'=>[]];
    foreach ($rows($proposed) as [$date,$clock,$dest,$rem,$mills]) {
        $key=pulso_delivery_key((string)$date,(string)$clock,(string)$dest,(string)$rem);
        if (isset($next[$key])) {
            $change['duplicate']=true;
            return $change;
        }
        $next[$key]=(int)$mills;
        $docs[$date.'/'.strtoupper($rem)]=true;
        $days[$date]=true;
    }
    if (!$current) return $change;
    $missingDocs=[]; $missingDays=[]; $affected=[];
    foreach ($rows($current) as [$date,$clock,$dest,$rem,$mills]) {
        $key=pulso_delivery_key((string)$date,(string)$clock,(string)$dest,(string)$rem);
        $revised=$next[$key]??0;
        // Descontar una coincidencia una sola vez si el lote antiguo tenía duplicados.
        unset($next[$key]);
        if ($revised>=(int)$mills) continue;
        $change[$revised===0?'missing':'reduced']++;
        $change['lost_mills']+=(int)$mills-$revised;
        $doc=$date.'/'.strtoupper($rem);
        if (!isset($days[$date])) $missingDays[$date]=true;
        if (!isset($docs[$doc])) $missingDocs[$doc]=true;
        if (!isset($affected[$doc]) && count($change['examples'])<5) {
            $change['examples'][]=$rem.' ('.$date.')';
        }
        $affected[$doc]=true;
    }
    $change['days']=count($missingDays);
    $change['docs']=count($missingDocs);
    $change['affected']=count($affected);
    return $change;
}

function pa_lost_volume(int $mills): string
{
    return intdiv($mills,1000).','.str_pad((string)($mills%1000),3,'0',STR_PAD_LEFT);
}

function pa_problem(array $batch, array $stats, array $change): string
{
    if ($change['duplicate']) return 'El mismo equipo, recibo, fecha y hora aparecen más de una vez. Corrija el archivo de origen.';
    if (!(int)$stats['rows_n'] || (int)$stats['invalid_n'] || (int)$stats['rows_n']!==(int)$batch['row_count']
        || (string)$stats['gallons']!==(string)$batch['volume']) {
        return 'El corte está vacío, contiene valores inválidos o no coincide con los totales de la importación.';
    }
    $today = (new DateTimeImmutable('now', new DateTimeZone('America/Bogota')))->format('Y-m-d');
    if ($stats['end_at']>$today) return 'El corte contiene fechas posteriores al día de hoy en Colombia.';
    $bid = (int)$batch['id'];
    $dup = q('SELECT remision FROM deliveries WHERE batch_id=? GROUP BY remision
        HAVING MIN(delivered_on)<>MAX(delivered_on) LIMIT 1',[$bid])->fetchColumn();
    if ($dup!==false) return 'La remisión '.$dup.' tiene fechas diferentes en este mismo lote.';
    // El lote vigente del mismo proyecto se sustituye en la misma transacción.
    $collision = q("SELECT src.remision FROM
        (SELECT DISTINCT remision FROM deliveries WHERE batch_id=?) src
        JOIN deliveries other_d ON other_d.remision=src.remision
        JOIN batches other_b ON other_b.id=other_d.batch_id AND other_b.project_id=other_d.project_id
        WHERE other_b.status='published' AND other_b.project_id<>? LIMIT 1",[$bid,$batch['project_id']])->fetchColumn();
    if ($collision!==false) return 'La remisión '.$collision.' ya está publicada en otro proyecto. Revise ambos cortes.';
    return '';
}

// La revisión cambia también al restaurar el mismo lote. Una pestaña abierta
// antes del cambio no puede volver a autorizar una lectura por accidente.
function pa_meter_revision(int $project): int
{
    return (int)q("SELECT id FROM audit_events WHERE target LIKE ?
        AND action_key IN ('pulso.batch.publish','pulso.batch.withdraw','pulso.batch.restore',
            'pulso.meter.enable','pulso.meter.disable','pulso.meter.reset')
        ORDER BY id DESC LIMIT 1",['project:'.$project.'/%'])->fetchColumn();
}

function pa_change_meter(bool $enable): int
{
    $project = pa_id($_POST['project_id']??null);
    $batch = pa_id($_POST['batch_id']??null);
    $revision = pa_id($_POST['meter_revision']??null,true);
    $state = q('SELECT meter_from_id,meter_batch_id FROM projects WHERE id=? FOR UPDATE',[$project])->fetch();
    if (!$state) throw new DomainException('El proyecto no está disponible.');
    $live = q("SELECT id FROM batches WHERE project_id=? AND status='published' FOR UPDATE",[$project])->fetchAll(PDO::FETCH_COLUMN);
    if (count($live)!==1 || (int)$live[0]!==$batch || pa_meter_revision($project)!==$revision) {
        throw new DomainException('El corte o la autorización cambió. Actualice la página antes de continuar.');
    }
    $target = 'project:'.$project.'/batch:'.$batch;
    if (!$enable) {
        q('UPDATE projects SET meter_from_id=NULL,meter_batch_id=NULL WHERE id=?',[$project]);
        audit('pulso.meter.disable',$target.'/from:'.(int)$state['meter_from_id']);
        return $batch;
    }
    if (($_POST['confirm_meter']??'')!=='1') {
        throw new DomainException('Confirme la autorización para mostrar las lecturas de este proyecto.');
    }
    if ($state['meter_from_id']!==null || $state['meter_batch_id']!==null) {
        throw new DomainException('Desactive las lecturas antes de cambiar la entrega inicial.');
    }
    $first = pa_id($_POST['meter_from_id']??null);
    if (!q('SELECT id FROM deliveries WHERE id=? AND project_id=? AND batch_id=?
        AND delivered_on IS NOT NULL AND delivered_time IS NOT NULL FOR UPDATE',[$first,$project,$batch])->fetchColumn()) {
        throw new DomainException('El ID de entrega debe pertenecer al corte publicado de este proyecto.');
    }
    q('UPDATE projects SET meter_from_id=?,meter_batch_id=? WHERE id=?',[$first,$batch,$project]);
    audit('pulso.meter.enable',$target.'/from:'.$first);
    return $batch;
}

function pa_change_batch(string $action): int
{
    $id = pa_id($_POST['batch_id']??null);
    $expected = pa_id($_POST['current_id']??null,true);
    if (($_POST['confirm']??'')!=='1') throw new DomainException('Confirme la operación sobre el corte.');
    // El universo es compartido entre proyectos. Usar siempre el mismo orden
    // de bloqueo antes de comprobar duplicados y sustituir el corte completo.
    q('SELECT id FROM projects ORDER BY id FOR UPDATE')->fetchAll();
    $batch = q('SELECT * FROM batches WHERE id=? FOR UPDATE',[$id])->fetch();
    if (!$batch) throw new DomainException('No se encontró el lote.');
    $project = (int)$batch['project_id'];
    $active = q("SELECT id FROM batches WHERE project_id=? AND status='published' FOR UPDATE",[$project])->fetchAll(PDO::FETCH_COLUMN);
    if (count($active)>1 || (int)($active[0]??0)!==$expected) {
        throw new DomainException('El corte vigente cambió. Vuelva a revisar la vista previa antes de confirmar.');
    }
    $required = ['withdraw'=>'published','publish'=>'draft','restore'=>'archived'];
    if ($batch['status']!==$required[$action]) {
        throw new DomainException('El estado del lote cambió. Actualice la página.');
    }
    if ($action!=='withdraw') {
        $change = pa_compare_batch($id,$expected);
        $issue = pa_problem($batch,pa_totals($id),$change);
        if ($issue!=='') throw new DomainException($issue);
        if ($change['affected']) {
            if (($_POST['confirm_loss']??'')!=='1') {
                throw new DomainException('El corte quita entregas o reduce volúmenes. Revise la comparación y confirme la reducción de cobertura.');
            }
            audit('pulso.batch.coverage_loss','project:'.$project.'/batch:'.$id.'/before:'.$expected
                .'/rows:'.$change['missing'].'/reduced:'.$change['reduced'].'/mills:'.$change['lost_mills']);
        }
    }
    $reset=q('UPDATE projects SET meter_from_id=NULL,meter_batch_id=NULL WHERE id=?
        AND (meter_from_id IS NOT NULL OR meter_batch_id IS NOT NULL)',[$project]);
    if ($reset->rowCount()) audit('pulso.meter.reset','project:'.$project.'/batch:'.$expected);
    if ($expected) {
        q("UPDATE batches SET status='archived' WHERE id=? AND project_id=? AND status='published'",[$expected,$project]);
    }
    if ($action!=='withdraw') {
        q("UPDATE batches SET status='published' WHERE id=?",[$id]);
    }
    audit('pulso.batch.'.$action,'project:'.$project.'/batch:'.$id.'/before:'.$expected);
    return $id;
}

function pa_post(): void
{
    global $db,$user;
    $action = $_POST['action']??'';
    $base = '/admin/datos';
    if ($action==='import') {
        $pid = pa_id($_POST['project_id']??null);
        $file = $_FILES['csv']??[];
        if (!is_array($file) || ($file['error']??-1)!==UPLOAD_ERR_OK || !is_string($file['tmp_name']??null)
            || !is_uploaded_file($file['tmp_name']) || !is_string($file['name']??null)
            || strtolower(pathinfo($file['name'],PATHINFO_EXTENSION))!=='csv') {
            throw new DomainException('Elija un CSV válido y compruebe el límite de carga del alojamiento.');
        }
        $id = ingest($db,$pid,$file['tmp_name'],(int)$user['id']);
        audit('pulso.batch.review','project:'.$pid.'/batch:'.$id);
        redirect_to($base.'?lote='.$id);
        return;
    }
    $query = '';
    $db->beginTransaction();
    try {
        if (in_array($action,['client','project'],true)) {
            pa_create($action==='project');
        } elseif (in_array($action,['grant','revoke'],true)) {
            pa_access($action);
        } elseif (in_array($action,['publish','restore','withdraw'],true)) {
            $query = 'lote='.pa_change_batch($action).'&';
        } elseif (in_array($action,['meter_enable','meter_disable'],true)) {
            $query = 'lote='.pa_change_meter($action==='meter_enable').'&';
        } else {
            throw new DomainException('Seleccione una operación de administración.');
        }
        $db->commit();
    } catch (Throwable $e) {
        if ($db->inTransaction()) $db->rollBack();
        throw $e;
    }
    redirect_to($base.'?'.$query.'ok=1');
}

function pa_label(array $project): string
{
    return h($project['client_name'].' · '.$project['project_name']);
}

function pa_options(array $projects): string
{
    $html = '<option value="">Seleccione un proyecto</option>';
    foreach ($projects as $entry) $html.='<option value="'.(int)$entry['id'].'">'.pa_label($entry).'</option>';
    return $html;
}

function pa_status(string $value): string
{
    return ['draft'=>'Borrador','published'=>'Publicado','archived'=>'Archivado'][$value]??'Estado desconocido';
}

function pa_meter_controls(int $project, int $batch): void
{
    $revision = pa_meter_revision($project);
    $state = q('SELECT meter_from_id,meter_batch_id FROM projects WHERE id=?',[$project])->fetch();
    $configured = $state['meter_from_id']!==null || $state['meter_batch_id']!==null;
    $enabled = $state['meter_from_id']!==null && (int)$state['meter_batch_id']===$batch;
    ?>
    <section class="panel" id="lecturas">
     <h2>Odómetro u horómetro</h2>
     <p><strong><?= $enabled?'Visible desde el ID de entrega '.(int)$state['meter_from_id']:'Oculto' ?></strong> · Solo para este proyecto y corte.</p>
     <p>Solo se muestran lecturas numéricas mayores que 1 desde el ID indicado, incluido ese registro. También se exige que la fecha y hora de entrega sean iguales o posteriores a las de ese registro.</p>
     <p class="muted">Al reemplazar, retirar o restaurar un corte, las lecturas se ocultan automáticamente. Para cambiar el inicio, desactívelas y vuelva a autorizarlas.</p>
     <form method="post" action="/admin/datos"><?= csrf() ?>
      <input type="hidden" name="project_id" value="<?= $project ?>">
      <input type="hidden" name="batch_id" value="<?= $batch ?>">
      <input type="hidden" name="meter_revision" value="<?= $revision ?>">
      <?php if ($configured): ?>
       <button class="button secondary" name="action" value="meter_disable">Ocultar lecturas</button>
      <?php else: ?>
       <p>Busque el ID de entrega en la tabla de este corte.</p>
       <label>ID de entrega inicial<input type="text" name="meter_from_id" inputmode="numeric" pattern="[1-9][0-9]{0,18}" maxlength="19" required></label>
       <label><input type="checkbox" name="confirm_meter" value="1" required> Autorizo mostrar estas lecturas en el detalle y en las descargas de quienes tengan permiso de exportación.</label>
       <button class="button" name="action" value="meter_enable">Mostrar lecturas desde esta entrega</button>
      <?php endif ?>
     </form>
    </section>
    <?php
}

function pa_preview(int $id): void
{
    $batch = q('SELECT b.*,c.name client_name,p.name project_name FROM batches b
        JOIN projects p ON p.id=b.project_id JOIN clients c ON c.id=p.client_id WHERE b.id=?',[$id])->fetch();
    if (!$batch) {abort_http(404);return;}
    $current = q("SELECT id,row_count,volume FROM batches WHERE project_id=? AND status='published' LIMIT 1",[$batch['project_id']])->fetch();
    $stats = pa_totals($id);
    $live = $batch['status']==='published';
    $action = $live?'withdraw':($batch['status']==='draft'?'publish':'restore');
    $change = $live?null:pa_compare_batch($id,(int)($current['id']??0));
    $error = $live?'':pa_problem($batch,$stats,$change);
    $prior = !$live && $current?pa_totals((int)$current['id']):null;
    $page = min(pa_id($_GET['pagina']??'1'),max(1,(int)ceil((int)$stats['rows_n']/25)));
    $offset = ($page-1)*25;
    $rows = q('SELECT id,delivered_on,delivered_time,front,destination,gallons,remision
        FROM deliveries WHERE batch_id=? AND project_id=? ORDER BY delivered_on DESC,delivered_time DESC,id DESC LIMIT 25 OFFSET '.$offset,
        [$id,$batch['project_id']])->fetchAll();
    ?>
    <div class="row"><a href="/admin/datos">← Volver a datos</a><span><?= pa_status($batch['status']) ?></span></div>
    <h2>Corte <?= $id ?> · <?= pa_label($batch) ?></h2>
    <section class="panel">
     <h2><?= (int)$stats['rows_n'] ?> entregas · <?= h((string)$stats['gallons']) ?> gal</h2>
     <p><?= (int)$stats['docs'] ?> remisiones · <?= h((string)$stats['start_at']) ?> a <?= h((string)$stats['end_at']) ?></p>
     <p class="muted">Sin hora <?= (int)$stats['no_time'] ?></p>
     <p class="muted">Huella del archivo <?= h(substr($batch['file_hash'],0,16)) ?>…</p>
     <?php if ($error!==''): ?><p role="alert"><strong>Publicación bloqueada.</strong> <?= h($error) ?></p>
     <?php else: ?>
      <?php if ($live): ?><p>Retirar este corte dejará el proyecto sin entregas visibles. Podrá restaurar un corte archivado desde el historial.</p>
      <?php elseif ($current): ?><p>Este corte reemplazará <strong>todas</strong> las entregas actualmente visibles del proyecto. Se archivará el corte <?= (int)$current['id'] ?> con <?= (int)$current['row_count'] ?> filas y <?= h((string)$current['volume']) ?> gal.</p>
      <?php else: ?><p>El proyecto aún no tiene un corte vigente. Este lote se mostrará a las cuentas con acceso al proyecto.</p><?php endif ?>
      <?php if ($prior): ?>
       <h3>Comparación con el corte vigente</h3>
       <div class="table-scroll" role="region" tabindex="0" aria-label="Comparación de cortes">
        <table><thead><tr><th>Corte</th><th>Desde</th><th>Hasta</th><th>Remisiones</th><th>Entregas</th><th>Galones</th></tr></thead><tbody>
         <?php foreach (['Vigente'=>$prior,'Propuesto'=>$stats] as $label=>$values): ?>
          <tr><th scope="row"><?= $label ?></th>
           <?php foreach (['start_at','end_at','docs','rows_n','gallons'] as $column): ?><td><?= h((string)$values[$column]) ?></td><?php endforeach ?>
          </tr>
         <?php endforeach ?>
        </tbody></table>
       </div>
       <?php if ($change['affected']): ?>
        <div role="alert">
         <p><strong>Se reducirá el histórico visible.</strong> Entregas ausentes <?= $change['missing'] ?> · Entregas con menor volumen <?= $change['reduced'] ?> · Volumen retirado <?= pa_lost_volume($change['lost_mills']) ?> gal.</p>
         <p>Remisiones afectadas <?= $change['affected'] ?> · Remisiones que desaparecerán <?= $change['docs'] ?> · Días que desaparecerán <?= $change['days'] ?>.</p>
         <p>Revise estas remisiones<?= $change['affected']>5?' y las demás afectadas':'' ?>. <?= h(implode(', ',$change['examples'])) ?>.</p>
         <p>La comparación usa fecha, hora, equipo y remisión. El volumen retirado se calcula antes de sumar otras entregas. Si solo quería agregar registros, importe el acumulado completo.</p>
        </div>
       <?php else: ?><p>El nuevo corte conserva las entregas y los volúmenes anteriores.</p><?php endif ?>
      <?php endif ?>
      <form method="post" action="/admin/datos"><?= csrf() ?>
       <input type="hidden" name="action" value="<?= $action ?>">
       <input type="hidden" name="batch_id" value="<?= $id ?>">
       <input type="hidden" name="current_id" value="<?= (int)($current['id']??0) ?>">
       <?php if ($prior && $change['affected']): ?>
        <label><input type="checkbox" name="confirm_loss" value="1" required> Revisé las diferencias y autorizo retirar o reducir estas entregas del histórico visible.</label>
       <?php endif ?>
       <label><input type="checkbox" name="confirm" value="1" required> Confirmo la empresa, el proyecto, el periodo y el volumen de este corte.</label>
       <button class="button<?= $live?' secondary':'' ?>"><?= ['withdraw'=>'Retirar publicación','publish'=>'Publicar corte','restore'=>'Restaurar este corte'][$action] ?></button>
      </form>
     <?php endif ?>
    </section>
    <?php if ($live) pa_meter_controls((int)$batch['project_id'],$id); ?>
    <section class="panel">
     <h2>Detalle del lote</h2>
     <div class="table-scroll" tabindex="0" role="region" aria-label="Entregas del lote">
      <table><thead><tr><th>ID de entrega</th><th>Fecha</th><th>Hora</th><th>Frente</th><th>Destino</th><th>Galones</th><th>Remisión</th></tr></thead>
       <tbody><?php foreach ($rows as $row): ?><tr><?php foreach (['id','delivered_on','delivered_time','front','destination','gallons','remision'] as $key): ?><td><?= h((string)($row[$key]??'—')) ?></td><?php endforeach ?></tr><?php endforeach ?></tbody>
      </table>
     </div>
     <nav class="row" aria-label="Páginas del lote">
      <?php if ($page>1): ?><a href="/admin/datos?lote=<?= $id ?>&amp;pagina=<?= $page-1 ?>">Anterior</a><?php endif ?>
      <span>Página <?= $page ?> de <?= max(1,(int)ceil((int)$stats['rows_n']/25)) ?></span>
      <?php if ($offset+25<(int)$stats['rows_n']): ?><a href="/admin/datos?lote=<?= $id ?>&amp;pagina=<?= $page+1 ?>">Siguiente</a><?php endif ?>
     </nav>
    </section>
    <?php
}

function pulso_admin(): void
{
    global $user;
    if (($user['role']??'') !== 'admin') {abort_http(403);return;}
    if ($_SERVER['REQUEST_METHOD']==='POST') {pa_post();return;}
    if (($_GET['plantilla']??'')==='1') {
        if (ob_get_level()>0) ob_clean();
        header('Cache-Control: private, no-store');
        header('Content-Type: text/csv; charset=UTF-8');
        header('Content-Disposition: attachment; filename="CI_Pulso_Plantilla.csv"');
        echo "\xEF\xBB\xBFsource_ref,delivered_on,delivered_time,front,destination,gallons,remision,ticket,odometer,receipt\r\n";
        exit;
    }
    if (($_GET['ok']??'')==='1') echo '<p role="status" class="notice">Cambios guardados.</p>';
    if (isset($_GET['lote'])) {pa_preview(pa_id($_GET['lote']));return;}
    $clients = q('SELECT id,name FROM clients ORDER BY name')->fetchAll();
    $projects = q('SELECT p.id,p.name project_name,c.name client_name FROM projects p
        JOIN clients c ON c.id=p.client_id ORDER BY c.name,p.name')->fetchAll();
    $clientUsers = q("SELECT id,name,email FROM users WHERE role='cliente' ORDER BY name,email")->fetchAll();
    $permissions = q("SELECT g.user_id,g.project_id,u.name,u.email,g.can_export,c.name client_name,p.name project_name
        FROM grants_project g JOIN users u ON g.user_id=u.id JOIN projects p ON g.project_id=p.id
        JOIN clients c ON p.client_id=c.id WHERE u.role='cliente' ORDER BY c.name,p.name,u.name")->fetchAll();
    $count = (int)q('SELECT COUNT(*) FROM batches')->fetchColumn();
    $pages = max(1,(int)ceil($count/25));
    $page = min(pa_id($_GET['pagina']??'1'),$pages);
    $offset = ($page-1)*25;
    $batches = q("SELECT b.id,b.status,b.created_at,b.row_count,b.volume,c.name client_name,p.name project_name
        FROM batches b JOIN projects p ON b.project_id=p.id JOIN clients c ON c.id=p.client_id
        ORDER BY b.id DESC LIMIT 25 OFFSET ".$offset)->fetchAll();
    ?>
    <p class="muted">Cada proyecto muestra un solo corte a la vez. Las cuentas de cliente pueden consultar varios proyectos de la misma empresa.</p>
    <nav class="row" aria-label="Gestión de entregas"><a href="#empresas">Empresas y proyectos</a><a href="#permisos">Permisos</a><a href="#carga">Importar</a><a href="#historial">Historial de cortes</a></nav>
    <section id="empresas">
     <div class="grid">
      <form class="panel" action="/admin/datos" method="post"><?= csrf() ?>
       <h2>Empresa</h2>
       <input type="hidden" name="action" value="client">
       <label>Nombre o razón social<input type="text" name="name" required maxlength="150"></label>
       <button class="button">Crear empresa</button>
      </form>
      <div class="panel">
       <h2>Proyecto</h2>
       <?php if (!$clients): ?><p>Cree la primera empresa para asignarle un proyecto.</p><?php else: ?>
       <form action="/admin/datos" method="post"><?= csrf() ?>
        <input type="hidden" name="action" value="project">
        <label>Empresa<select name="client_id" required>
         <option value="">Seleccione una empresa</option>
         <?php foreach ($clients as $client): ?><option value="<?= (int)$client['id'] ?>"><?= h($client['name']) ?></option><?php endforeach ?>
        </select></label>
        <label>Nombre del proyecto<input type="text" name="name" required maxlength="150"></label>
        <button class="button">Crear proyecto</button>
       </form>
       <?php endif ?>
      </div>
     </div>
    </section>
    <section class="panel" id="permisos">
     <h2>Acceso por proyecto</h2>
     <p>Los cambios de permisos cierran las sesiones de la cuenta afectada. <a href="/admin/usuarios">Administrar usuarios</a></p>
     <?php if (!$projects || !$clientUsers): ?>
      <p class="muted">Cree un proyecto y una cuenta de cliente para comenzar.</p>
     <?php else: ?>
      <form action="/admin/datos" method="post"><?= csrf() ?>
       <input type="hidden" name="action" value="grant">
       <label>Cuenta de cliente<select name="user_id" required>
        <option value="">Seleccione una cuenta</option>
        <?php foreach ($clientUsers as $account): ?><option value="<?= (int)$account['id'] ?>"><?= h($account['name'].' · '.$account['email']) ?></option><?php endforeach ?>
       </select></label>
       <div class="grid">
        <label>Empresa y proyecto<select name="project_id" required><?= pa_options($projects) ?></select></label>
        <label>Permiso<select name="permission" required>
         <option value="read">Solo consulta</option><option value="export">Consulta y exportación CSV</option>
        </select></label>
       </div>
       <button class="button">Asignar o actualizar permiso</button>
      </form>
     <?php endif ?>
     <?php if ($permissions): ?>
      <h3>Permisos asignados</h3>
      <div class="table-scroll" role="region" tabindex="0" aria-label="Permisos por usuario">
       <table><thead><tr><th>Cuenta</th><th>Empresa y proyecto</th><th>Permiso</th><th>Acción</th></tr></thead>
       <tbody><?php foreach ($permissions as $access): ?>
        <tr><td><?= h($access['name']) ?><br><?= h($access['email']) ?></td><td><?= pa_label($access) ?></td>
         <td><?= $access['can_export']?'Consulta y CSV':'Consulta' ?></td>
         <td><form method="post" action="/admin/datos"><?= csrf() ?>
          <input type="hidden" name="action" value="revoke">
          <input type="hidden" name="project_id" value="<?= (int)$access['project_id'] ?>">
          <input type="hidden" name="user_id" value="<?= (int)$access['user_id'] ?>">
          <button class="button secondary" aria-label="Retirar acceso de <?= h($access['email']) ?> a <?= pa_label($access) ?>">Retirar acceso</button>
         </form></td></tr>
       <?php endforeach ?></tbody></table>
      </div>
     <?php endif ?>
    </section>
    <section class="panel" id="carga">
     <h2>Importar un corte completo</h2>
     <p>Suba un CSV de un único proyecto. La carga se guarda como borrador para revisión. Si el archivo es idéntico a uno ya cargado en ese proyecto, se abrirá el lote existente.</p>
     <p><a href="/admin/datos?plantilla=1">Descargar plantilla CSV</a></p>
     <details><summary>Formato y controles de carga</summary>
      <p>Se admiten hasta 30.000 entregas en UTF-8, separadas por coma, con un máximo de 24 MiB por archivo y sujeto al límite del alojamiento. Conserve el encabezado de la plantilla.</p>
      <ul>
       <li><code>source_ref</code> identifica una única fila de origen.</li>
       <li><code>delivered_on</code> usa AAAA-MM-DD y <code>delivered_time</code> usa HH:MM:SS en hora de Colombia.</li>
       <li><code>destination</code> requiere una placa o un código verificable del equipo o tanque.</li>
       <li><code>gallons</code> debe ser positivo. Use punto decimal y hasta tres decimales.</li>
       <li><code>remision</code> y <code>receipt</code> deben coincidir. Use el primer campo «No. recibo» del consolidado. Una remisión puede incluir varios destinos en un mismo proyecto y fecha.</li>
       <li><code>front</code> y <code>ticket</code> pueden quedar vacíos. Deje <code>ticket</code> en blanco en las nuevas cargas.</li>
       <li><code>odometer</code> es opcional y se almacena de forma privada, con hasta 64 caracteres en una sola línea. Se admite también un CSV de nueve columnas que omita este campo tanto en el encabezado como en todas las filas.</li>
      </ul>
     </details>
     <?php if ($projects): ?>
      <form method="post" action="/admin/datos" enctype="multipart/form-data"><?= csrf() ?>
       <input type="hidden" name="action" value="import">
       <label>Empresa y proyecto<select name="project_id" required><?= pa_options($projects) ?></select></label>
       <label>Archivo de entregas<input type="file" name="csv" accept=".csv,text/csv" required></label>
       <button class="button">Validar y revisar</button>
      </form>
     <?php else: ?><p>Cree un proyecto antes de importar.</p><?php endif ?>
    </section>
    <section class="panel" id="historial">
     <h2>Historial de cortes</h2>
     <?php if (!$batches): ?><p>Todavía no se ha importado ningún corte.</p><?php else: ?>
      <div class="table-scroll" tabindex="0" role="region" aria-label="Historial de importaciones">
       <table><thead><tr><th>Corte</th><th>Empresa y proyecto</th><th>Cargado en Colombia</th><th>Entregas</th><th>Galones</th><th>Estado</th><th>Acción</th></tr></thead>
       <tbody><?php foreach ($batches as $row): ?><tr>
        <td><?= (int)$row['id'] ?></td><td><?= pa_label($row) ?></td><td><?= h($row['created_at']) ?></td>
        <td><?= (int)$row['row_count'] ?></td><td><?= h($row['volume']) ?></td><td><?= pa_status($row['status']) ?></td>
        <td><a href="/admin/datos?lote=<?= (int)$row['id'] ?>"><?= ['draft'=>'Revisar y publicar','published'=>'Revisar o retirar','archived'=>'Revisar y restaurar'][$row['status']] ?></a>
        <?php if ($row['status']==='published'): ?><br><a href="/admin/datos?lote=<?= (int)$row['id'] ?>#lecturas">Configurar lecturas</a><?php endif ?></td>
       </tr><?php endforeach ?></tbody></table>
      </div>
      <?php if ($pages>1): ?><nav class="row" aria-label="Páginas de lotes">
       <?php if ($page>1): ?><a href="/admin/datos?pagina=<?= $page-1 ?>#historial">Anterior</a><?php endif ?>
       <span>Página <?= $page ?> de <?= $pages ?></span>
       <?php if ($page<$pages): ?><a href="/admin/datos?pagina=<?= $page+1 ?>#historial">Siguiente</a><?php endif ?>
      </nav><?php endif ?>
     <?php endif ?>
    </section>
    <?php
}
