<?php
declare(strict_types=1);

/**
 * Muestra agregada independiente de la analítica voluntaria. Una firma común
 * por documento y semana limita la escritura a las zonas emitidas. No identifica
 * ni deduplica a personas. Un cliente modificado podría repetir una solicitud,
 * por lo que el mapa es orientativo y nunca equivale a usuarios o conversiones.
 */
const MAPA_SEMANAS=12;
const MAPA_MIN=20;
const MAPA_MAX=250000;
const MAPA_ANCHOS=['m'=>'Menos de 768 px','a'=>'Desde 768 px'];
const MAPA_EXCLUIR=['s-pqr-band','calculadora-precios'];

function mapa_instalar(): void {
    if (!an_site()) throw new DomainException('El mapa está reservado al sitio oficial.');
    q("CREATE TABLE IF NOT EXISTS mapa_control (
        id TINYINT UNSIGNED PRIMARY KEY, enabled TINYINT UNSIGNED NOT NULL,
        revision INT UNSIGNED NOT NULL, week_start DATE, total INT UNSIGNED NOT NULL DEFAULT 0
    ) ENGINE=InnoDB");
    q("CREATE TABLE IF NOT EXISTS mapa_semanal (
        week_start DATE NOT NULL, route VARCHAR(180) NOT NULL, zone_key VARCHAR(48) NOT NULL,
        viewport CHAR(1) NOT NULL, cell_no TINYINT UNSIGNED NOT NULL, hits INT UNSIGNED NOT NULL,
        PRIMARY KEY(week_start,route,zone_key,viewport,cell_no)
    ) ENGINE=InnoDB DEFAULT CHARSET=ascii COLLATE=ascii_bin");
    q('INSERT IGNORE INTO mapa_control(id,enabled,revision) VALUES(1,1,1)');
    mapa_limpiar();
}
function mapa_limpiar(): void {
    $oldest=an_week(MAPA_SEMANAS)[0];
    q('DELETE FROM mapa_semanal WHERE week_start<?',[$oldest]);
    q('UPDATE mapa_control SET week_start=NULL,total=0 WHERE id=1 AND week_start<?',[$oldest]);
}
function mapa_control(): ?array {
    global $db;
    if (!$db || !an_site()) return null;
    try {return q('SELECT enabled,revision FROM mapa_control WHERE id=1')->fetch()?:null;}
    catch(PDOException $e) {
        if ($e->getCode()==='42S02') return null;
        throw $e;
    }
}
function mapa_activo(): bool {
    return !empty(mapa_control()['enabled']);
}
function mapa_firma(string $payload): string {
    global $cfg;
    return hash_hmac('sha256',"ci.mapa.1\n".$cfg['origin']."\n".$payload,$cfg['key']);
}
function mapa_excluir(): bool {
    global $user,$cfg;
    return !an_site() || empty($cfg['key']) || !empty($user) || !empty($_COOKIE) ||
        !empty($_SERVER['HTTP_COOKIE']) || an_bot_or_optout() ||
        ($_SERVER['QUERY_STRING']??'')!=='' || str_contains($_SERVER['REQUEST_URI']??'','?');
}
function mapa_inyectar(string $html,string $path,string $mode=''): string {
    if ($mode!=='' || !an_route($path) || mapa_excluir() || ($_SERVER['REQUEST_METHOD']??'')!=='GET'
        || http_response_code()>=400 || !str_contains($html,'</body>')) return $html;
    try {
        if (!str_starts_with($path,'/noticias/') && !isset(cms_catalog()['pages'][$path])) return $html;
        $state=mapa_control();
        if (empty($state['enabled'])) return $html;
        preg_match_all('~\bdata-track="([a-z][a-z0-9-]{0,47})"~',$html,$matches);
        $zones=array_keys(array_filter(array_count_values($matches[1]),static fn($n)=>$n===1));
        $zones=array_values(array_diff($zones,MAPA_EXCLUIR));
        if (!$zones || count($zones)>128) return $html;
        $payload=base64_encode(json_encode([an_week(0)[0],(int)$state['revision'],$path,$zones],
            JSON_THROW_ON_ERROR|JSON_UNESCAPED_SLASHES));
        $script='<script defer referrerpolicy="no-referrer" src="/assets/mapa.js?v=270101" data-mapa="'.
            $payload.'.'.mapa_firma($payload).'"></script>';
        return str_replace('</body>',$script.'</body>',$html);
    } catch(Throwable $e) {
        // No interferir en la carga del sitio ni registrar información de la solicitud.
        return $html;
    }
}
function mapa_validar(array $data): array {
    an_require(array_is_list($data) && count($data)===4);
    [$ticket,$index,$width,$cell]=$data;
    an_require(is_string($ticket) && is_int($index) && $index>=0 && $index<128 &&
        is_string($width) && isset(MAPA_ANCHOS[$width]) && is_int($cell) && $cell>=0 && $cell<32);
    [$payload,$signature]=array_pad(explode('.',$ticket,2),2,'');
    an_require(hash_equals(mapa_firma($payload),$signature));
    $bytes=base64_decode($payload,true);
    an_require($bytes!==false);
    $fields=json_decode($bytes,true,4,JSON_THROW_ON_ERROR);
    an_require(is_array($fields) && array_is_list($fields) && count($fields)===4);
    [$week,$revision,$route,$zones]=$fields;
    an_require($week===an_week(0)[0] && is_int($revision) && is_string($route) && an_route($route)
        && is_array($zones) && is_string($zones[$index]??null) && !in_array($zones[$index],MAPA_EXCLUIR,true)
        && preg_match('~^[a-z][a-z0-9-]{0,47}$~D',$zones[$index])===1);
    return [$week,$revision,$route,$zones[$index],$width,$cell];
}
function mapa_contar(array $sample): void {
    global $db;
    [$week,$revision,$route,$zone,$width,$cell]=$sample;
    $db->beginTransaction();
    try {
        // El único límite de aplicación es global, semanal e independiente del visitante.
        $counter=q('UPDATE mapa_control SET total=IF(week_start=?,total+1,1),week_start=?
            WHERE id=1 AND enabled=1 AND revision=? AND (week_start IS NULL OR week_start<>? OR total<?)',
            [$week,$week,$revision,$week,MAPA_MAX]);
        if (!$counter->rowCount()) { $db->rollBack();return; }
        q('INSERT INTO mapa_semanal(week_start,route,zone_key,viewport,cell_no,hits)
            VALUES(?,?,?,?,?,1) ON DUPLICATE KEY UPDATE hits=hits+1',[$week,$route,$zone,$width,$cell]);
        $db->commit();
    } catch(Throwable $e) {
        if ($db->inTransaction()) $db->rollBack();
        throw $e;
    }
}
function mapa_api(): never {
    global $cfg;
    if (mapa_excluir()) abort_http(404);
    if (($_SERVER['REQUEST_METHOD']??'')!=='POST') abort_http(405);
    if (($_SERVER['HTTP_ORIGIN']??'')!==$cfg['origin'] || ($_SERVER['HTTP_SEC_FETCH_SITE']??'same-origin')!=='same-origin'
        || ($_SERVER['HTTP_X_CI_MAPA']??'')!=='1' || !empty($_SERVER['HTTP_REFERER'])) abort_http(403);
    if (strtolower(trim(explode(';',$_SERVER['CONTENT_TYPE']??'')[0]))!=='application/json'
        || (int)($_SERVER['CONTENT_LENGTH']??0)>10000) abort_http(400);
    try {
        $raw=file_get_contents('php://input',false,null,0,10001);
        an_require(is_string($raw) && strlen($raw)<=10000);
        $data=json_decode($raw,false,3,JSON_THROW_ON_ERROR);
        an_require(is_array($data));
        $sample=mapa_validar($data);
        if (!mapa_activo()) abort_http(404);
        mapa_contar($sample);
        http_response_code(204);exit;
    } catch (InvalidArgumentException|JsonException $e) {abort_http(400);}
      catch (Throwable $e) {abort_http(503);}
}

/** Solo sumas de celdas publicables de semanas enteras ya concluidas, sin desglose de personas. */
function mapa_resumen(array $dates): array {
    if (!mapa_control()) return [];
    $start=max($dates[0],an_week(MAPA_SEMANAS)[0]);
    $end=min($dates[1],an_week(1)[1]);
    return q('SELECT route,SUM(hits) AS actions FROM mapa_semanal WHERE week_start>=?
        AND DATE_ADD(week_start, INTERVAL 6 DAY)<=? AND hits>=?
        GROUP BY route ORDER BY actions DESC,route',[$start,$end,MAPA_MIN])->fetchAll();
}
function mapa_admin_post(): never {
    global $user,$db;
    if (($user['role']??'')!=='admin' || !an_site() || ($_SERVER['REQUEST_METHOD']??'')!=='POST'
        || empty($_SESSION['csrf']) || !is_string($_POST['_csrf']??null)
        || !hash_equals($_SESSION['csrf'],$_POST['_csrf'])) abort_http(403);
    $action=$_POST['mapa_accion']??'';
    $rev=$_POST['mapa_revision']??'';
    if (!in_array($action,['activar','pausar'],true) || !is_string($rev) || !ctype_digit($rev)) abort_http(400);
    $enabled=(int)($action==='activar');
    $db->beginTransaction();
    try {
        $changed=q('UPDATE mapa_control SET enabled=?,revision=revision+1 WHERE id=1 AND revision=? AND enabled<>?',
            [$enabled,(int)$rev,$enabled]);
        if (!$changed->rowCount()) throw new DomainException('El mapa ya cambió. Actualiza la página y revisa su estado.');
        audit('mapa.'.$action,'mapa-publico');
        $db->commit();
    } catch(Throwable $e) {
        if ($db->inTransaction()) $db->rollBack();
        throw $e;
    }
    header('Location: '.AN_HOME.'#mapa-publico',true,303);exit;
}

function mapa_zona(string $zone): string {
    $key=preg_replace('/-\d+$/','',$zone);
    $name=match ($key) {
        'cabecera'=>'Cabecera','menu'=>'Menú','cotizar-menu'=>'Cotización en el menú','pie'=>'Pie de página',
        'cotizar','cotizar-noticia'=>'Solicitar cotización','ficha'=>'Ficha de proveedor',
        's-inicio','s-mast','s-si-top','s-pf-hero'=>'Presentación','s-bloque'=>'Contenido',
        's-pf-directory'=>'Servicios y productos','s-pf-catalog'=>'Catálogo','s-pf-guides'=>'Guías de compra',
        's-pf-scope'=>'Alcance del servicio','s-pf-use'=>'Aplicaciones','s-preguntas'=>'Preguntas frecuentes',
        's-referencias'=>'Clientes','s-pale','s-next','s-pitch'=>'Siguiente paso',
        'noticias-inicio'=>'Noticias en la portada','portada-noticias'=>'Noticias del sector','nota'=>'Artículo',
        's-si-plan'=>'Planeación del proyecto','s-si-directory'=>'Sectores','s-directory'=>'Directorio',
        default=>ucfirst(str_replace('-',' ',preg_replace('/^s-/','',$key)))
    };
    return $name.($key===$zone?'':' '.substr($zone,strlen($key)+1));
}
function mapa_filtrar(string $field,array $options): string {
    $v=$_GET[$field]??'';
    return is_string($v) && in_array($v,$options,true)?$v:$options[0];
}
function mapa_panel(): void {
    global $user;
    if (($user['role']??'')!=='admin' || !an_site()) abort_http(403);
    $control=mapa_control();
    if (!$control) {
        echo '<section class="panel" id="mapa-publico"><h2>Mapa de primeros clics</h2><p>Preparación pendiente.</p></section>';
        return;
    }
    $active=(bool)$control['enabled'];
    $weeks=array_map('strval',range(1,MAPA_SEMANAS));
    $offset=(int)mapa_filtrar('mapa_semana',$weeks);
    $week=an_week($offset);
    $rows=q('SELECT route,zone_key,viewport,cell_no,hits FROM mapa_semanal WHERE week_start=? AND hits>=?
        ORDER BY route,zone_key,viewport,cell_no',[$week[0],MAPA_MIN]);
    $groups=[];
    while ($r=$rows->fetch()) {
        if (!an_route($r['route']) || !isset(MAPA_ANCHOS[$r['viewport']])) continue;
        $groups[$r['route']][$r['zone_key']][$r['viewport']][(int)$r['cell_no']]=(int)$r['hits'];
    }
    if ($groups) {
        $page=mapa_filtrar('mapa_pagina',array_keys($groups));
        $zone=mapa_filtrar('mapa_zona',array_keys($groups[$page]));
        $width=mapa_filtrar('mapa_ancho',array_keys($groups[$page][$zone]));
        $cells=$groups[$page][$zone][$width];
        $peak=max($cells);
    }
    ?>
    <section class="panel mapa" id="mapa-publico" aria-labelledby="mapa-titulo">
      <div class="mapa-top"><div><h2 id="mapa-titulo">Mapa de primeros clics</h2>
        <p class="mapa-state"><?=$active?'Conteo activo':'Conteo en pausa'?></p></div>
        <form method="post" action="<?=AN_HOME?>"><?=csrf()?>
          <input type="hidden" name="mapa_revision" value="<?=(int)$control['revision']?>">
          <button class="secondary" name="mapa_accion" value="<?=$active?'pausar':'activar'?>"><?=$active?'Pausar mapa':'Activar mapa'?></button>
        </form>
      </div>
      <p>Se cuenta como máximo el primer clic o toque en una zona habilitada por carga de página.
        Cada cuadrícula representa una zona pública, de izquierda a derecha y de arriba abajo.</p>
      <p class="muted">Solo se muestran celdas con al menos <?=MAPA_MIN?> clics en una misma semana cerrada y grupo de ancho.
        No contamos personas ni vinculamos los clics con cotizaciones. La medición voluntaria se controla por separado.</p>
      <form class="mapa-filter" action="<?=AN_HOME?>#mapa-publico" method="get">
        <label>Semana de Colombia<select name="mapa_semana">
          <?php foreach ($weeks as $n): ?><option value="<?=$n?>"<?=(int)$n===$offset?' selected':''?>><?=h(an_period(an_week((int)$n)))?></option><?php endforeach;?>
        </select></label>
        <?php if ($groups): ?>
        <label>Página<select name="mapa_pagina">
          <?php foreach ($groups as $p=>$_): ?><option value="<?=h($p)?>"<?=$p===$page?' selected':''?>><?=h($p==='/'?'Inicio':$p)?></option><?php endforeach;?>
        </select></label>
        <label>Zona<select name="mapa_zona">
          <?php foreach ($groups[$page] as $z=>$_): ?><option value="<?=h($z)?>"<?=$z===$zone?' selected':''?>><?=h(mapa_zona($z).' · '.$z)?></option><?php endforeach;?>
        </select></label>
        <label>Ancho<select name="mapa_ancho">
          <?php foreach ($groups[$page][$zone] as $w=>$_): ?><option value="<?=h($w)?>"<?=$w===$width?' selected':''?>><?=h(MAPA_ANCHOS[$w])?></option><?php endforeach;?>
        </select></label>
        <?php endif; ?>
        <button>Ver mapa</button>
      </form>
      <?php if (!$groups): ?>
        <div class="mapa-empty"><strong>Aún no hay una muestra suficiente en esta semana.</strong>
          <p>La semana actual se consolida el próximo lunes. Puedes consultar las <?=MAPA_SEMANAS?> semanas anteriores.</p></div>
      <?php else: ?>
        <p class="muted">Al cambiar la página, pulsa «Ver mapa» para actualizar las zonas disponibles.</p>
        <figure>
          <figcaption><strong><?=h($page==='/'?'Inicio':$page)?> · <?=h(mapa_zona($zone))?></strong>
            <span><?=h(MAPA_ANCHOS[$width])?> · <?=h(an_period($week))?></span></figcaption>
          <div class="mapa-grid" role="list" aria-label="Ocho columnas por cuatro filas"><?php
            for ($i=0;$i<32;$i++) {
                $count=$cells[$i]??null;
                $level=$count===null?0:(int)ceil(5*$count/$peak);
                $label='Fila '.(intdiv($i,8)+1).', columna '.($i%8+1).' · '.($count===null?'Sin muestra suficiente':$count.' clics');
                echo '<span class="mapa-c'.$level.'" role="listitem" aria-label="'.h($label).'" title="'.h($label).'">'.($count??'—').'</span>';
            }
          ?></div>
          <div class="mapa-scale"><span>Menor</span><i class="mapa-c1"></i><i class="mapa-c2"></i><i class="mapa-c3"></i><i class="mapa-c4"></i><i class="mapa-c5"></i><span>Mayor · <?=$peak?></span></div>
          <p class="muted">Color relativo al valor máximo de esta cuadrícula. Una raya indica muestra insuficiente.</p>
        </figure>
      <?php endif; ?>
    </section>
    <?php
}
