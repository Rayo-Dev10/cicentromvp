<?php
/**
 * Vista privada de entregas. El controlador resuelve sesión, proyectos y permisos
 * en cada petición, incluida la descarga. No se admiten proyectos desde cookies.
 */
declare(strict_types=1);

if (!isset($db, $user['id'], $projects) || !$db instanceof PDO || !is_array($projects)
    || !function_exists('layout_start') || !function_exists('layout_end') || !function_exists('h')) {
    http_response_code(403);
    exit;
}

function ci_pulso_fail(int $status, string $message): void {
    http_response_code($status);
    layout_start('Entregas');
    echo '<main class="pu"><div class="pu-shell pu-card"><h1>Entregas</h1><p role="alert">'
        . h($message) . '</p><a class="pu-link" href="/entregas">Volver a entregas</a></div></main>';
    layout_end();
    exit;
}

function ci_pulso_arg(string $name, int $limit = 255): string {
    if (!isset($_GET[$name])) return '';
    $v = $_GET[$name];
    if (!is_string($v) || strlen($v) > $limit * 4 || preg_match('/[\x00-\x1f\x7f]/', $v) || !preg_match('//u', $v)) {
        ci_pulso_fail(400, 'Revisa los valores de búsqueda.');
    }
    return trim($v);
}

function ci_pulso_day(string $day): string {
    return $day === '' ? '—' : implode('/', array_reverse(explode('-', $day)));
}

// MySQL devuelve SUM(DECIMAL) como texto. No convertir los totales a float.
function ci_pulso_qty(string $number, bool $csv = false): string {
    [$whole, $fraction] = array_pad(explode('.', $number, 2), 2, '');
    $fraction = str_pad($fraction, 3, '0');
    if (!$csv) {
        $whole = preg_replace('/\B(?=(\d{3})+(?!\d))/', '.', $whole);
        if (substr($fraction, -1) === '0') $fraction = substr($fraction, 0, -1);
    }
    return $whole . ',' . $fraction;
}

function ci_pulso_csv_text(?string $value): string {
    $s = (string) $value;
    return preg_match('/^(?:[\x00-\x20]*[=+@-]|[\t\r\n])/', $s) ? "'" . $s : $s;
}

function ci_pulso_url(array $filters, array $changes = [], string $anchor = ''): string {
    $query = http_build_query(array_filter(array_replace($filters, $changes), static function ($v) {
        return $v !== null && $v !== '';
    }), '', '&', PHP_QUERY_RFC3986);
    return '/entregas' . ($query === '' ? '' : '?' . $query) . ($anchor === '' ? '' : '#' . $anchor);
}

header('Cache-Control: private, no-store, max-age=0');
header('Referrer-Policy: no-referrer');
header('X-Robots-Tag: noindex, nofollow, noarchive');

$allowed = [];
foreach ($projects as $project) {
    $id = (string) $project['id'];
    if (preg_match('/^[1-9][0-9]*$/D', $id)) $allowed[$id] = $project;
}
if (!$allowed) {
    if (isset($_GET['csv'])) ci_pulso_fail(403, 'No hay proyectos habilitados para exportar.');
    layout_start('Entregas');
    echo '<main class="pu"><div class="pu-shell pu-card"><h1>Entregas</h1><p>Tu cuenta aún no tiene proyectos habilitados. Solicita acceso al responsable de tu empresa.</p></div></main>';
    layout_end();
    return;
}

$filters = [];
foreach (['proyecto','desde','hasta','frente','destino','documento','remision','tirilla','agrupar'] as $name) {
    $filters[$name] = ci_pulso_arg($name);
}
$projectId = $filters['proyecto'];
if ($projectId !== '' && !isset($allowed[$projectId])) {
    ci_pulso_fail(403, 'Este proyecto no está habilitado para tu cuenta.');
}
foreach (['desde','hasta'] as $key) {
    $value = $filters[$key];
    if ($value === '') continue;
    if (!preg_match('/^(\d{4})-(\d{2})-(\d{2})$/D', $value, $parts)
        || !checkdate((int)$parts[2], (int)$parts[3], (int)$parts[1])) {
        ci_pulso_fail(400, 'Elige fechas válidas para la consulta.');
    }
}
if ($filters['desde'] !== '' && $filters['hasta'] !== '' && $filters['desde'] > $filters['hasta']) {
    ci_pulso_fail(400, 'La fecha inicial debe ser anterior o igual a la fecha final.');
}
$groups = [
    'destino' => ['Destino', 'd.destination'],
    'frente' => ['Frente', 'd.front'],
    'proyecto' => ['Proyecto', 'd.project_id'],
    'remision' => ['Remisión', 'd.remision'],
];
$group = $filters['agrupar'] ?: 'destino';
if (!isset($groups[$group])) ci_pulso_fail(400, 'Selecciona una agrupación válida.');

$scope = $projectId === '' ? $allowed : [$projectId => $allowed[$projectId]];
$canExport = true;
foreach ($scope as $project) {
    if ((string)($project['can_export'] ?? '') !== '1') $canExport = false;
}
$csv = ci_pulso_arg('csv');
if ($csv !== '' && $csv !== '1') ci_pulso_fail(400, 'Descarga no disponible.');
if ($csv === '1' && !$canExport) ci_pulso_fail(403, 'Selecciona un proyecto con permiso de exportación.');

$query = static function (string $sql, array $args) use ($db): PDOStatement {
    $stmt = $db->prepare($sql);
    $stmt->execute($args);
    return $stmt;
};
// Este fragmento se reutiliza para todas las lecturas, incluso las opciones de filtro.
$from = " FROM deliveries d JOIN batches b ON b.id=d.batch_id AND b.project_id=d.project_id
    AND b.status='published'";
$where = ' WHERE d.project_id IN (' . implode(',',array_fill(0,count($scope),'?')) . ')';
$base = $from . $where;
$args = array_keys($scope);
foreach (['desde'=>'d.delivered_on>=?', 'hasta'=>'d.delivered_on<=?', 'frente'=>'d.front=?',
          'destino'=>'d.destination=?', 'remision'=>'d.remision=?','tirilla'=>'d.ticket=?'] as $key=>$condition) {
    if ($filters[$key] === '') continue;
    $where .= ' AND ' . $condition;
    $args[] = $filters[$key];
}
if ($filters['documento'] !== '') {
    $where .= ' AND (INSTR(LOWER(d.remision), LOWER(?))>0 OR INSTR(LOWER(d.ticket), LOWER(?))>0)';
    $args[] = $filters['documento'];
    $args[] = $filters['documento'];
}
$select = $from . $where;
// Nunca se entrega el valor almacenado sin comprobar su autorización en SQL.
// Se compara tanto el orden de carga como el momento efectivo de la entrega.
$detailFrom = $from . " JOIN projects p ON p.id=d.project_id
    LEFT JOIN deliveries anchor_row ON anchor_row.id=p.meter_from_id
        AND p.meter_batch_id=b.id AND anchor_row.batch_id=b.id
        AND anchor_row.project_id=p.id" . $where;
$meter = "CASE WHEN d.id>=anchor_row.id
        AND (d.delivered_on,d.delivered_time)>=(anchor_row.delivered_on,anchor_row.delivered_time)
        AND d.odometer REGEXP '^[0-9]{1,15}([.][0-9]{1,3})?$' AND d.odometer NOT REGEXP '[^0-9.]'
        THEN CASE WHEN CAST(d.odometer AS DECIMAL(18,3))>1 THEN d.odometer END END";
$fields = "SELECT d.project_id,d.delivered_on,d.delivered_time,d.front,d.destination,d.gallons,d.remision,d.ticket,
    $meter AS meter_reading";
$order = ' ORDER BY d.delivered_on DESC, d.delivered_time DESC, d.id DESC';
if ($csv === '1') {
    // El CSV corresponde a toda la selección, independientemente de la página.
    $ownsTransaction = !$db->inTransaction();
    if ($ownsTransaction) $db->beginTransaction();
    $showMeter = (bool)$query("SELECT 1 $detailFrom AND ($meter) IS NOT NULL LIMIT 1",$args)->fetchColumn();
    if ($db->getAttribute(PDO::ATTR_DRIVER_NAME) === 'mysql') {
        $db->setAttribute(Pdo\Mysql::ATTR_USE_BUFFERED_QUERY, false);
    }
    $stmt = $query($fields . $detailFrom . $order, $args);
    // Liberar el búfer de la vista antes de transmitir el CSV por filas.
    if (ob_get_level()>0 && (ob_get_status()['flags'] & PHP_OUTPUT_HANDLER_REMOVABLE)) ob_end_clean();
    header('Content-Type: text/csv; charset=UTF-8');
    $filePrefix = ($cfg['training'] ?? false) === true ? 'CI_Pulso_PRUEBA_' : 'CI_Pulso_';
    header('Content-Disposition: attachment; filename="' . $filePrefix . 'entregas_corte_parcial_' . date('Y-m-d') . '.csv"');
    header('X-Content-Type-Options: nosniff');
    $out = fopen('php://output','wb');
    fwrite($out, "\xEF\xBB\xBF");
    $columns = ['Cliente','Proyecto','Fecha','Hora','Frente','Destino','Galones','Remisión','Tirilla'];
    if ($showMeter) $columns[]='Odómetro u horómetro';
    $written = fputcsv($out,$columns,';','"','')!==false;
    $emitted = 0;
    while ($row = $stmt->fetch(PDO::FETCH_ASSOC)) {
        $project = $scope[$row['project_id']];
        $values = [
            ci_pulso_csv_text((string)$project['client_name']), ci_pulso_csv_text((string)$project['name']),
            $row['delivered_on'], $row['delivered_time'] ?? '', ci_pulso_csv_text($row['front']),
            ci_pulso_csv_text($row['destination']), ci_pulso_qty((string)$row['gallons'],true),
            ci_pulso_csv_text($row['remision']), ci_pulso_csv_text($row['ticket'])
        ];
        if ($showMeter) $values[]=str_replace('.',',',(string)$row['meter_reading']);
        if (fputcsv($out,$values,';','"','')===false) { $written=false;break; }
        $emitted++;
    }
    $stmt->closeCursor();
    if ($ownsTransaction) $db->rollBack();
    $written = fflush($out) && $written;
    fclose($out);
    // Se registra la generación en el servidor, no la recepción en el equipo.
    if ($written && !connection_aborted()) {
        $target = count($scope)===1?'project:'.array_key_first($scope):'projects:'.count($scope);
        try {
            audit('entregas.csv_generado',$target.'/rows:'.$emitted);
        } catch (Throwable $error) {
            // El CSV ya se ha enviado. Nunca añadir texto de error a sus filas.
            error_log('CIC: no se pudo registrar la generación del CSV de entregas.');
        }
    }
    exit;
}

$requestedPage = ci_pulso_arg('pagina', 10);
if ($requestedPage !== '' && !preg_match('/^[1-9][0-9]{0,9}$/D', $requestedPage)) {
    ci_pulso_fail(400, 'La página solicitada no es válida.');
}
$perPage = 25;
// Trabajar con el mismo corte para los indicadores, la gráfica y la tabla.
$ownsTransaction = !$db->inTransaction();
if ($ownsTransaction) $db->beginTransaction();
try {
    // El mismo alcance autorizado para todo el proyecto, sin depender de la página visible.
    // EXISTS puede detenerse en la primera tirilla y comparte el viaje SQL del corte.
    $ids = array_keys($scope);
    $meta = $query("SELECT MAX(d.delivered_on) AS last_day,
        EXISTS(SELECT 1 $base AND d.ticket>'') AS has_ticket" . $base,
        array_merge($ids,$ids))->fetch(PDO::FETCH_ASSOC);
    $cut = (string)$meta['last_day'];
    $hasTicket = (bool)$meta['has_ticket'];
    $options = [];
    foreach (['frente'=>'d.front','destino'=>'d.destination'] as $field=>$column) {
        $options[$field] = $query("SELECT DISTINCT $column" . $base . " AND $column<>'' ORDER BY $column", array_keys($scope))->fetchAll(PDO::FETCH_COLUMN);
    }
    $hasFront = !empty($options['frente']);
    $projectHeading = $hasFront ? 'Proyecto / Frente' : 'Proyecto';
    if (!$hasFront) {
        unset($groups['frente']);
        if ($group==='frente') $filters['agrupar']=$group='destino';
    }
    $stats = $query('SELECT COUNT(*) AS total,COALESCE(SUM(d.gallons),0) AS volume,
        COUNT(DISTINCT d.project_id,d.delivered_on,d.remision) AS documents,MIN(d.delivered_on) AS first_day,MAX(d.delivered_on) AS last_day'
        . $select,$args)->fetch(PDO::FETCH_ASSOC);
    $total = (int)$stats['total'];
    $documents = (int)$stats['documents'];
    $pages = max(1,(int)ceil($total/$perPage));
    $pageNo = min($pages,max(1,(int)$requestedPage));
    $offset = ($pageNo-1)*$perPage;
    $entries = $query($fields . $detailFrom . $order . " LIMIT $perPage OFFSET $offset",$args)->fetchAll(PDO::FETCH_ASSOC);
    $column = $groups[$group][1];
    $projectGroup = $group === 'remision' ? ',d.project_id,d.delivered_on' : '';
    $bars = $query("SELECT $column AS label, SUM(d.gallons) AS volume$projectGroup" . $select
        . " GROUP BY $column$projectGroup ORDER BY volume DESC,label$projectGroup LIMIT 9",$args)->fetchAll(PDO::FETCH_ASSOC);
} finally {
    if ($ownsTransaction && $db->inTransaction()) $db->rollBack();
}
$clients = array_unique(array_column($scope,'client_name'));
$showClient = count(array_unique(array_column($allowed,'client_name'))) > 1;
$projectLabel = static function (array $entry) use ($showClient): string {
    return $showClient
        ? $entry['client_name'] . ' · ' . $entry['name'] : (string)$entry['name'];
};
$link = static function (array $change, string $anchor='') use ($filters): string {
    return h(ci_pulso_url($filters, $change, $anchor));
};
$cutLabel = $cut !== '' ? ci_pulso_day($cut) : 'Sin entregas publicadas';
$hasMore = count($bars)>8;
$largest = count($bars) ? (float)$bars[0]['volume'] : 0;
$rank = array_slice($bars,0,8);
layout_start('Entregas');
?>
<main class="pu" aria-labelledby="pu-title">
 <div class="pu-shell">
  <div class="pu-head">
   <div>
    <span class="pu-badge"><?= h(count($clients)===1 ? (string)reset($clients) : 'CI Pulso') ?></span>
    <h1 id="pu-title">Entregas de ACPM</h1>
    <p>Este corte incluye únicamente entregas con remisión y puede ser parcial.</p>
   </div>
   <?php if ($cut !== ''): ?>
   <div class="pu-date">Última entrega publicada<strong><?= h($cutLabel) ?></strong></div>
   <?php endif ?>
  </div>

  <form id="pu-filters" class="pu-card pu-filters<?= $hasFront?'':' pu-compact' ?>" action="/entregas#pu-summary" method="get" aria-label="Consultar entregas">
   <label class="pu-project">Proyecto
    <select name="proyecto" id="pu-project">
     <option value="">Todos los proyectos</option>
     <?php foreach ($allowed as $id => $entry): ?>
      <option value="<?= h((string)$id) ?>" <?= (string)$id === $projectId ? 'selected' : '' ?>><?= h($projectLabel($entry)) ?></option>
     <?php endforeach ?>
    </select>
   </label>
   <label>Desde<input type="date" name="desde" value="<?= h($filters['desde']) ?>"></label>
   <label>Hasta<input type="date" name="hasta" value="<?= h($filters['hasta']) ?>"></label>
   <label class="pu-document"><?= $hasTicket?'Tirilla o remisión':'Remisión (N.º de recibo)' ?>
    <input name="documento" type="search" maxlength="255" placeholder="Buscar por número" value="<?= h($filters['documento']) ?>">
   </label>
   <?php foreach (['frente'=>['Frente','Todos los frentes'],'destino'=>['Equipo o tanque','Todos los destinos']] as $key=>$labels):
       if ($key==='frente' && !$hasFront) continue; ?>
   <label class="pu-<?= $key ?>"><?= $labels[0] ?>
    <select name="<?= $key ?>" <?= !$options[$key] && $filters[$key]===''?'disabled':'' ?>>
     <option value=""><?= $labels[1] ?></option>
     <?php foreach ($options[$key] as $val): ?>
      <option value="<?= h((string)$val) ?>" <?= (string)$val===$filters[$key]?'selected':'' ?>><?= h((string)$val) ?></option>
     <?php endforeach ?>
     <?php if ($filters[$key] !== '' && !in_array($filters[$key], $options[$key],true)): ?>
      <option selected value="<?= h($filters[$key]) ?>"><?= h($filters[$key]) ?></option>
     <?php endif ?>
    </select>
   </label>
   <?php endforeach ?>
   <label class="pu-group">Agrupar gráfico por
    <select name="agrupar">
     <?php foreach ($groups as $value=>$option): ?>
      <option value="<?= $value ?>" <?= $value===$group?'selected':'' ?>><?= $option[0] ?></option>
     <?php endforeach ?>
    </select>
   </label>
   <div class="pu-actions">
    <button type="submit" class="pu-button">Aplicar</button>
    <a class="pu-link" href="/entregas">Restablecer</a>
   </div>
   <?php foreach (['remision'=>'Remisión','tirilla'=>'Tirilla'] as $key=>$title):
       if ($filters[$key]==='' || ($key==='tirilla' && !$hasTicket)) continue; ?>
    <input type="hidden" name="<?= $key ?>" value="<?= h($filters[$key]) ?>">
    <a class="pu-chip" href="<?= $link([$key=>'']) ?>" aria-label="Quitar filtro de <?= h($title) ?>"><?= $title ?> <?= h($filters[$key]) ?> <span aria-hidden="true">×</span></a>
   <?php endforeach ?>
  </form>

  <div class="pu-duo" id="pu-summary">
   <div class="pu-kpi">
    <svg aria-hidden="true" viewBox="0 0 300 200" fill="none" stroke="currentColor" stroke-width="1.5">
     <path d="M0 110H117L166 60H238L305 -7M35 191L114 112H179L272 205M85 215L188 112H248L316 44M195 219L245 169H315"/>
     <path stroke="#ffdd21" stroke-width="3" d="M25 147H110L165 92H223L266 49"/>
     <circle cx="266" cy="49" r="14" fill="#ffdd21" stroke-width="3"/><circle cx="266" cy="49" r="6" fill="#ffdd21" stroke="none"/>
    </svg>
    <h2>ACPM entregado</h2>
    <div role="status">
     <strong class="pu-sum"><?= h(ci_pulso_qty((string)$stats['volume'])) ?> <span>gal</span></strong>
     <span><?= $total ?> <?= $total===1?'entrega':'entregas' ?> · <?= $documents ?> <?= $documents===1?'remisión':'remisiones' ?></span>
    </div>
    <small><?php if ($total): ?><?= $stats['first_day']===$stats['last_day'] ? 'Entregas del ' : 'Del ' ?><?= h(ci_pulso_day($stats['first_day'])) ?><?php if ($stats['first_day']!==$stats['last_day']): ?> al <?= h(ci_pulso_day($stats['last_day'])) ?><?php endif ?><?php else: ?>Sin entregas en esta selección<?php endif ?></small>
   </div>
   <div class="pu-card pu-plot">
    <h2>Galones por <?= ['destino'=>'destino','proyecto'=>'proyecto','frente'=>'frente','remision'=>'remisión'][$group] ?></h2>
    <?php if ($rank): ?>
     <p><?= $hasMore?'Se muestran los 8 mayores volúmenes. ':'' ?>Elige una barra para filtrar.</p>
     <div class="pu-bars">
     <?php foreach ($rank as $bar):
         $value = (string)$bar['label'];
         $label = $value;
         if ($group === 'proyecto') $label = $projectLabel($scope[$value]);
         if ($group === 'remision') {
             $label .= ' · ' . ci_pulso_day($bar['delivered_on']);
             if (count($scope)>1) $label .= ' · ' . $scope[$bar['project_id']]['name'];
         }
         $selected = $filters[$group] === $value;
         $change = [$group=>$selected ? '' : $value];
         if ($group==='remision') {
             $selected = $selected && $projectId === (string)$bar['project_id']
                 && $filters['desde'] === $bar['delivered_on'] && $filters['hasta'] === $bar['delivered_on'];
             $change = $selected ? ['remision'=>''] : [
                 'proyecto'=>(string)$bar['project_id'],'remision'=>$value,
                 'desde'=>$bar['delivered_on'],'hasta'=>$bar['delivered_on']
             ];
         }
         $ratio = $largest > 0 ? min(1, max(0, (float)$bar['volume'] / $largest)) : 0;
     ?>
      <?php if ($value!==''): ?>
       <a class="pu-bar<?= $selected?' is-active':'' ?>" href="<?= $link($change,'pu-filters') ?>" title="<?= h(($selected?'Quitar filtro de ':'Filtrar por ') . $label) ?>">
      <?php else: ?><div class="pu-bar"><?php endif ?>
       <span><?= h($label !== '' ? $label : 'Sin registrar') ?></span>
       <progress max="1" value="<?= number_format($ratio,8,'.','') ?>" aria-hidden="true"></progress>
       <strong><?= h(ci_pulso_qty((string)$bar['volume'])) ?></strong>
      <?php if ($value!==''): ?></a><?php else: ?></div><?php endif ?>
     <?php endforeach ?>
     </div>
    <?php else: ?>
     <p>No se encontraron registros. Amplía el periodo o cambia los filtros.</p>
     <a class="pu-link" href="/entregas">Restablecer filtros</a>
    <?php endif ?>
   </div>
  </div>

  <section class="pu-card pu-records" id="pu-records" aria-labelledby="pu-rows">
   <div class="pu-row">
    <div>
     <h2 id="pu-rows">Detalle de entregas</h2>
     <?php if ($total): ?>
     <p><?= $offset+1 ?>–<?= $offset+count($entries) ?> de <?= $total ?> · Selecciona una remisión para filtrar o abre el detalle de una entrega.</p>
     <?php endif ?>
    </div>
    <?php if ($total && $canExport): ?>
    <a class="pu-button pu-export" href="<?= $link(['csv'=>'1']) ?>">
     <svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/></svg>
     Exportar CSV
    </a>
    <?php elseif ($total && !$canExport): ?>
    <p><?= count($scope)>1 ? 'Para exportar, elige un proyecto con permiso de descarga.' : 'En este proyecto solo puedes consultar las entregas.' ?></p>
    <?php endif ?>
   </div>
   <?php if ($total): ?>
   <table aria-label="Entregas de ACPM de la selección">
    <thead><tr><th scope="col">Fecha y hora</th><th scope="col"><?= $projectHeading ?></th><th scope="col">Destino</th><th scope="col" class="pu-numeric">Galones</th><th scope="col">Remisión</th><?php if ($hasTicket): ?><th scope="col">Tirilla</th><?php endif ?><th scope="col">Detalle</th></tr></thead>
    <tbody>
    <?php foreach ($entries as $i=>$row):
        $project = $scope[$row['project_id']];
        $date = ci_pulso_day($row['delivered_on']);
        $time = $row['delivered_time'] ?? '';
        $rem = (string)$row['remision'];
        $ticket = trim((string)($row['ticket'] ?? ''));
        $destination = (string)($row['destination'] ?? '');
        $front = trim((string)($row['front'] ?? ''));
        $gallons = ci_pulso_qty((string)$row['gallons']);
        $remFilter = ['proyecto'=>(string)$row['project_id'],'remision'=>$rem,'documento'=>'','tirilla'=>'',
            'desde'=>$row['delivered_on'],'hasta'=>$row['delivered_on']];
    ?>
     <tr>
      <td data-label="Fecha y hora"><?= h($date) ?><?php if ($time!==''): ?><small><?= h($time) ?></small><?php endif ?></td>
      <td data-label="<?= $projectHeading ?>"><span><?= h((string)$project['name']) ?><?php if ($front !== ''): ?><small><?= h($front) ?></small><?php endif ?></span></td>
      <td data-label="Destino"><?= h($destination!==''?$destination:'—') ?></td>
      <td data-label="Galones" class="pu-numeric"><strong><?= h($gallons) ?></strong></td>
      <td data-label="Remisión"><a href="<?= $link($remFilter,'pu-filters') ?>" class="pu-rem" aria-label="Filtrar por remisión <?= h($rem) ?>"><?= h($rem) ?></a></td>
      <?php if ($hasTicket): ?><td data-label="Tirilla"><?php if ($ticket!==''): ?><a class="pu-link" href="<?= $link(['proyecto'=>(string)$row['project_id'],'tirilla'=>$ticket,'documento'=>''],'pu-filters') ?>"><?= h($ticket) ?></a><?php else: ?>—<?php endif ?></td><?php endif ?>
      <td data-label="Detalle">
       <details class="pu-details">
        <summary aria-label="Ver detalle de la entrega <?= $offset+$i+1 ?> de la remisión <?= h($rem) ?>">Ver</summary>
        <div class="pu-sheet">
         <span class="pu-badge">Entrega de ACPM</span>
         <h2>Remisión <?= h($rem) ?></h2>
         <p><?= h($date) ?><?= $time!==''?' · '.h($time).' COT':'' ?></p>
         <div class="pu-volume"><?= h($gallons) ?> gal <small>Volumen de esta entrega</small></div>
         <p>El corte incluye únicamente entregas con remisión y puede ser parcial.</p>
         <dl>
          <?php foreach (['Cliente'=>$project['client_name'],'Proyecto'=>$project['name'],'Frente'=>$front,'Equipo o tanque'=>$destination,'Tirilla'=>$ticket] as $title=>$val):
              if (($title==='Frente' || $title==='Tirilla') && $val==='') continue; ?>
           <div><dt><?= h($title) ?></dt><dd><?= (string)$val!==''?h((string)$val):'Sin registro' ?></dd></div>
          <?php endforeach ?>
          <?php if ($row['meter_reading']!==null): ?>
           <div><dt>Odómetro u horómetro</dt><dd><?= h(str_replace('.',',',$row['meter_reading'])) ?></dd></div>
          <?php endif ?>
         </dl>
         <a class="pu-link" href="<?= h(ci_pulso_url($remFilter)) ?>">Ver toda la remisión de este día</a>
        </div>
       </details>
      </td>
     </tr>
    <?php endforeach ?>
    </tbody>
   </table>
   <?php if ($pages>1): ?>
   <nav class="pu-pager" aria-label="Páginas de entregas">
    <?php if ($pageNo>1): ?><a class="pu-link" href="<?= $link(['pagina'=>$pageNo-1],'pu-records') ?>" rel="prev">Anterior</a><?php endif ?>
    <span>Página <?= $pageNo ?> de <?= $pages ?></span>
    <?php if ($pageNo<$pages): ?><a class="pu-link" href="<?= $link(['pagina'=>$pageNo+1],'pu-records') ?>" rel="next">Siguiente</a><?php endif ?>
   </nav>
   <?php endif ?>
   <p class="pu-note">Cada remisión se cuenta una vez por proyecto y fecha. Una descarga a tanque no determina cuánto consumió cada equipo.</p>
   <?php else: ?>
    <p class="pu-empty"><?= $cut===''?'No hay entregas publicadas en los proyectos seleccionados.':'No hay entregas para estos filtros.' ?></p>
   <?php endif ?>
  </section>

  <?php require_once __DIR__.'/modules.php';ci_pulso_sections($db,$user,$scope); ?>
  <dialog id="pu-dialog" aria-label="Detalle de la entrega">
   <form method="dialog"><button type="submit" class="pu-close" autofocus>Cerrar ×</button></form>
   <div id="pu-content"></div>
   <button type="button" class="pu-button" id="pu-print">Imprimir ficha</button>
  </dialog>
 </div>
</main>
<?php layout_end(); ?>
