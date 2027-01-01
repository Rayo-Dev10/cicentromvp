<?php
declare(strict_types=1);

/**
 * El servidor entrega por página una autorización efímera firmada. Solo acepta
 * las zonas presentes en ese HTML, sin texto, selectores, URL del navegador ni
 * campos de formularios. Cada lote cerrado suma una vista en una transacción.
 * No hay sesiones analíticas, trazados individuales ni tablas de eventos crudos.
 */
const AN_HOME='/admin/analitica';
const AN_WIDTHS=['m'=>'Celular · hasta 639 px','t'=>'Tableta · 640 a 1023 px','d'=>'Escritorio · 1024 a 1439 px','w'=>'Amplio · 1440 px o más'];
const AN_SCROLL=[25,50,75,90,100];
const AN_MIN=20;
const AN_VERSION='1';
// Cambiar también al revisar las finalidades o el aviso de medición.
const AN_NOTICE='1';
const AN_DETAIL=['views','actions','mouse_hits','touches','keyboard_hits','repeat_groups'];
const AN_SUMMARY=['active_seconds','s25','s50','s75','s90','s100'];

function an_site(): bool {
    global $cfg,$local;
    return ($cfg['app']??'')==='site' && (($cfg['origin']??'')==='https://cicentro.com.co' ||
        (PHP_SAPI==='cli-server' && !empty($local)));
}
function an_config(): ?array {
    global $db;
    if (!$db || !an_site()) return null;
    try {
        $row=q('SELECT enabled,revision,changed,approved_notice,reader_hash FROM web_measurement WHERE id=1')->fetch();
        if (!$row) return null;
        if ($row['approved_notice']!==AN_NOTICE) {
            $row['enabled']=false;
            $row['reader_hash']=null;
        }
        return $row;
    }
    catch (PDOException $e) {
        if ($e->getCode()!=='42S02') throw $e;
        return null;
    }
}
function an_route(string $path): bool {
    return strlen($path)<=180
        && preg_match('~^/(?:[a-z0-9-]+/)*$~D',$path)
        && !preg_match('~^/(?:admin|pqr|pqrs|cuenta|ingresar|registro|activar|salir|inicializar|verificar|pulso|ci-pulso|costeador|cotizar|cobertura|api|cron|privacidad|legal)(?:/|$)~',$path);
}
function an_bot_or_optout(): bool {
    return ($_SERVER['HTTP_SEC_GPC']??'')==='1' || ($_SERVER['HTTP_DNT']??'')==='1'
        || !empty($_SERVER['HTTP_PURPOSE']) || !empty($_SERVER['HTTP_SEC_PURPOSE'])
        || preg_match('~crawler|bot\b|spider|preview|headless|lighthouse|pagespeed~i',$_SERVER['HTTP_USER_AGENT']??'');
}
function an_sign(string $text): string {
    global $cfg;
    return hash_hmac('sha256',"cicentro.analitica.".AN_VERSION.".".AN_NOTICE."\n".$cfg['origin']."\n".$text,$cfg['key']);
}
function analitica_inyectar(string $html,string $path,string $mode=''): string {
    global $user,$cfg;
    if ($mode!=='' || !empty($user) || isset($_COOKIE[session_name()]) || !an_site() || !an_route($path)
        || an_bot_or_optout() || ($_SERVER['REQUEST_METHOD']??'')!=='GET'
        || http_response_code()>=400 || empty($cfg['key'])) return $html;
    try {
        // La firma semanal del mapa cambia sin que se modifique el diseño.
        $plantilla=$html;
        if (function_exists('mapa_inyectar')) $html=mapa_inyectar($html,$path,$mode);
        $cfgAn=an_config();
        if (empty($cfgAn['enabled'])) return $html;
        if (!str_starts_with($path,'/noticias/') && !isset(cms_catalog()['pages'][$path])) return $html;
        $out=$html;
        // El mapa nace exclusivamente en el HTML público aprobado por el servidor.
        preg_match_all('~\bdata-track="([a-z][a-z0-9-]{0,47})"~',$html,$matches);
        $zones=array_keys(array_filter(array_count_values($matches[1]),static fn($v)=>$v===1));
        if (!$zones && str_contains($out,'<main')) {
            $out=preg_replace('~<main\b~','<main data-track="principal"',$out,1);
            $zones=['principal'];
        }
        if (!$zones || count($zones)>128 || !str_contains($out,'</body>')) return $html;
        $layout=substr(hash('sha256',AN_VERSION."\n".$plantilla),0,12);
        $payload=base64_encode(json_encode([(int)$cfgAn['revision'],time()+3600,bin2hex(random_bytes(16)),
            $path,$layout,$zones],JSON_THROW_ON_ERROR|JSON_UNESCAPED_SLASHES));
        $token=$payload.'.'.an_sign($payload);
        $out=str_replace('</head>','<link rel="stylesheet" href="/assets/analitica.css?v=270101"></head>',$out);
        $control='<aside id="ci-medicion" aria-label="Preferencias de medición" hidden>'
          .'<div><strong>¿Nos permites medir también la lectura y el tiempo de actividad?</strong>'
          .'<p>Sumamos clics, zonas visibles, desplazamiento y tiempo de actividad. Excluimos formularios y áreas privadas. '
          .'Tu elección vale hasta 180 días en este navegador. Puedes cambiarla cuando quieras al pie de esta página. <a href="/privacidad/">Privacidad</a></p></div>'
          .'<div><button type="button" value="no">Rechazar</button><button type="button" value="si">Aceptar</button></div></aside>'
          .'<button id="ci-preferencia" type="button" hidden>Preferencias de medición</button>'
          .'<script defer src="/assets/analitica.js?v=270101" data-notice="'.AN_NOTICE.'" data-ticket="'.h($token).'"></script>';
        return str_replace('</body>',$control.'</body>',$out);
    } catch (Throwable $e) {
        // La analítica nunca impide servir el contenido público.
        error_log('CI medición inactiva '.(int)$e->getCode());
        return $html;
    }
}
function an_require(bool $valid): void {if (!$valid) throw new InvalidArgumentException();}
function an_uint($value,int $max): int {
    an_require(is_int($value) && $value>=0 && $value<=$max);
    return $value;
}
function an_validate(array $data,int $rev): array {
    an_require(count($data)===6 && ($data['permiso']??false)===true && is_string($data['ticket']??null));
    [$msg,$sig]=array_pad(explode('.',$data['ticket'],2),2,'');
    an_require(hash_equals(an_sign($msg),$sig));
    [$version,$expires,$once,$route,$layout,$allowed]=json_decode(base64_decode($msg,true),true,8,JSON_THROW_ON_ERROR);
    an_require($version===$rev && $expires>=time() && an_route($route));
    $width=$data['ancho']??null;
    an_require(is_string($width) && isset(AN_WIDTHS[$width]));
    $seconds=an_uint($data['activo']??null,3600);
    $depth=an_uint($data['lectura']??null,100);
    $input=$data['zonas']??null;
    an_require(is_array($input) && count($input)<=128);
    $zones=$cells=[]; $count=0;
    foreach ($input as $key=>$v) {
        an_require(in_array($key,$allowed,true) && is_array($v) && array_is_list($v) && count($v)===8);
        [$seen,$acted,$mouse,$touch,$keyboard,$repeat,$visible,$points]=$v;
        an_require(is_array($points) && array_is_list($points) && count($points)<=64);
        $metrics=[an_uint($seen,1),an_uint($acted,1),an_uint($mouse,128),an_uint($touch,128),an_uint($keyboard,128),an_uint($repeat,42),an_uint($visible,$seconds)];
        $n=$mouse+$touch+$keyboard;
        an_require($acted<=min($seen,$n) && $repeat*3<=$mouse+$touch && $seen+$n>0);
        $count+=$n;
        $total=0;
        foreach ($points as $pair) {
            an_require(is_array($pair) && array_is_list($pair) && count($pair)===2);
            $cell=an_uint($pair[0],287); $hits=an_uint($pair[1],128);
            an_require($hits>0 && !isset($cells[$key][$cell]));
            $cells[$key][$cell]=$hits;
            $total+=$hits;
        }
        an_require($total===$mouse+$touch && $count<=128);
        $zones[$key]=$metrics;
    }
    return [$route,$layout,$width,$zones,$cells,$seconds,$depth,$once,$expires];
}
function an_sum(string $table,array $dims,array $columns,array $rows): void {
    if (!$rows) return;
    // Nombres de tabla y columnas solo desde constantes internas.
    $keys=implode(',',array_merge($dims,$columns));
    $tuple='('.implode(',',array_fill(0,count($dims)+count($columns),'?')).')';
    $values=implode(',',array_fill(0,count($rows),$tuple));
    $update=implode(',',array_map(static fn($c)=>"$c=$c+VALUES($c)",$columns));
    q("INSERT INTO $table ($keys) VALUES $values ON DUPLICATE KEY UPDATE $update",array_merge(...$rows));
}
function an_cleanup(): void {
    q('DELETE FROM web_heat WHERE day_co<DATE_SUB(CURRENT_DATE,INTERVAL 90 DAY) LIMIT 5000');
    q('DELETE FROM web_metrics WHERE day_co<DATE_SUB(CURRENT_DATE,INTERVAL 13 MONTH) LIMIT 5000');
}
function an_write(array $batch,int $rev): void {
    global $db;
    [$route,$layout,$width,$zones,$cells,$seconds,$depth,$once,$expires]=$batch;
    $base=[date('Y-m-d'),$route,$layout,$width];
    $summary=array_map(static fn($cut)=>(int)($depth>=$cut),AN_SCROLL);
    $rows=[[...$base,'_',1,0,0,0,0,0,$seconds,...$summary]];
    $grid=[];
    ksort($zones);
    foreach ($zones as $key=>$totals) {
        $rows[]=[...$base,$key,...$totals,0,0,0,0,0];
        if (isset($cells[$key])) {
            ksort($cells[$key]);
            foreach ($cells[$key] as $cell=>$n) $grid[]=[...$base,$key,$cell,$n];
        }
    }
    $db->beginTransaction();
    try {
        // Una pausa durante la navegación invalida también páginas ya abiertas.
        $current=q('SELECT revision FROM web_measurement WHERE id=1 AND enabled=1 AND approved_notice=? LOCK IN SHARE MODE',[AN_NOTICE])->fetchColumn();
        if ($current===false || (int)$current!==$rev) { $db->rollBack();return; }
        // Marcador de un lote anónimo, sin vínculo con las métricas y con caducidad corta.
        $used=q('INSERT IGNORE INTO access_rates(token,hits,expires) VALUES(?,1,?)',[an_sign('lote/'.$once),$expires]);
        if (!$used->rowCount()) { $db->rollBack();return; }
        $dims=['day_co','route','layout_id','viewport','zone_key'];
        an_sum('web_metrics',$dims,[...AN_DETAIL,...AN_SUMMARY],$rows);
        an_sum('web_heat',[...$dims,'cell_no'],['hits'],$grid);
        $db->commit();
    } catch (Throwable $e) {
        if ($db->inTransaction()) $db->rollBack();
        throw $e;
    }
    if (random_int(1,80)===1) an_cleanup();
}
function analitica_api(): never {
    global $cfg;
    if (!an_site() || an_bot_or_optout() || !empty($_COOKIE) || empty($cfg['key'])) abort_http(404);
    if (($_SERVER['REQUEST_METHOD']??'')!=='POST') abort_http(405);
    if (($_SERVER['HTTP_ORIGIN']??'')!==$cfg['origin'] || ($_SERVER['HTTP_SEC_FETCH_SITE']??'same-origin')!=='same-origin') abort_http(403);
    if (strtolower(trim(explode(';',$_SERVER['CONTENT_TYPE']??'')[0]))!=='application/json'
        || !empty($_SERVER['QUERY_STRING']) || (int)($_SERVER['CONTENT_LENGTH']??0)>24576) abort_http(400);
    try {
        $control=an_config();
        if (empty($control['enabled'])) abort_http(404);
        throttle('web.measure',240);
        $raw=file_get_contents('php://input',false,null,0,24577);
        an_require(is_string($raw) && strlen($raw)<=24576);
        $data=json_decode($raw,true,10,JSON_THROW_ON_ERROR);
        an_require(is_array($data));
        $rev=(int)$control['revision'];
        an_write(an_validate($data,$rev),$rev);
        http_response_code(204);exit;
    } catch (InvalidArgumentException|JsonException $e) {abort_http(400);}
      catch (DomainException $e) {abort_http(429);}
      catch (Throwable $e) {error_log('CI medición no disponible '.(int)$e->getCode());abort_http(503);}
    exit;
}

/* Los únicos periodos consultables son semanas completas, disjuntas y de Bogotá.
 * No se proporcionan totales transversales para restar cortes pequeños. */
function an_week(int $offset): array {
    $end=(new DateTimeImmutable('monday this week',new DateTimeZone('America/Bogota')))
        ->modify('-'.($offset-1).' week');
    return [$end->modify('-7 days')->format('Y-m-d'),$end->modify('-1 day')->format('Y-m-d')];
}
function an_period(array $week): string {
    return date('d/m/Y',strtotime($week[0])).' al '.date('d/m/Y',strtotime($week[1]));
}
function an_labels(array $ids): string {
    return implode(',',array_map(static fn($key)=>"SUM($key) AS $key",$ids));
}
function an_rows(array $week,array $slice=[]): array {
    $ids=[...AN_DETAIL,...AN_SUMMARY];
    $columns=an_labels($ids);
    $filter=$slice?' AND route=? AND layout_id=? AND viewport=?':'';
    $stmt=q("SELECT route,layout_id,viewport,zone_key,$columns
        FROM web_metrics WHERE day_co BETWEEN ? AND ? $filter
        GROUP BY route,layout_id,viewport,zone_key HAVING SUM(views)>=".AN_MIN.'
        ORDER BY route,layout_id,viewport,zone_key',[...$week,...$slice]);
    $groups=[];
    while ($row=$stmt->fetch()) {
        $key=$row['route'].'|'.$row['layout_id'].'|'.$row['viewport'];
        $stats=[];
        foreach ($ids as $id) $stats[$id]=(int)$row[$id];
        $groups[$key][$row['zone_key']]=$stats;
    }
    return array_filter($groups,static fn($rows)=>isset($rows['_']));
}
function an_cells(array $week,array $slice,string $zone): array {
    return q('SELECT cell_no,SUM(hits) FROM web_heat
        WHERE day_co BETWEEN ? AND ? AND route=? AND layout_id=? AND viewport=? AND zone_key=?
        GROUP BY cell_no HAVING SUM(hits)>='.AN_MIN.' ORDER BY cell_no',
        [...$week,...$slice,$zone])->fetchAll(PDO::FETCH_KEY_PAIR);
}
function an_rate(array $r): float {
    return round($r['actions']*100/$r['views'],2);
}
function an_export(int $offset,bool $agent): never {
    $week=an_week($offset);
    $previous=an_week($offset+1);
    $out=[
        'esquema'=>'ci.analitica.1','zona_horaria'=>'America/Bogota','semana'=>$week,
        'comparacion'=>$previous,'minimo_exposiciones'=>AN_MIN,'anchos'=>AN_WIDTHS,
        'metodo'=>[
            'muestra'=>'Todas las vistas autorizadas recibidas. Se desconoce la fracción de visitas sin envío.',
            'unidad'=>'Lote cerrado al ocultar o abandonar la página. No equivale a personas.',
            'zona'=>'Al menos la mitad de la zona o de la pantalla durante un segundo continuo.',
            'tasa_pct'=>'Exposiciones con activación posterior divididas por exposiciones.',
            'repeticiones'=>'Grupos no solapados de tres clics o toques en dos segundos.',
            'ausencias'=>'Un corte sin muestra suficiente, sin cobertura o sin captura no implica cero.',
            'uso'=>'Proponer hipótesis verificables para revisión humana. No atribuir ventas ni publicar cambios.'
        ],
        'cortes'=>[]
    ];
    $before=an_rows($previous);
    foreach (an_rows($week) as $key=>$rows) {
        [$route,$layout,$width]=explode('|',$key);
        $summary=$rows['_'];
        $slice=[
            'ruta'=>$route,'version'=>$layout,'ancho'=>$width,'vistas'=>$summary['views'],
            'vistas_previas'=>$before[$key]['_']['views']??null,
            'segundos_activos_medios'=>round($summary['active_seconds']/$summary['views'],1),
            'alcance'=>[],'zonas'=>[]
        ];
        foreach (AN_SCROLL as $pct) $slice['alcance'][]=['hito_pct'=>$pct,'vistas'=>$summary['s'.$pct]];
        unset($rows['_']);
        foreach ($rows as $id=>$r) {
            $old=$before[$key][$id]??null;
            $slice['zonas'][]=[
                'id'=>$id,'exposiciones'=>$r['views'],'con_activacion'=>$r['actions'],
                'tasa_pct'=>an_rate($r),'raton'=>$r['mouse_hits'],'toques'=>$r['touches'],
                'teclado'=>$r['keyboard_hits'],'repeticiones'=>$r['repeat_groups'],
                'segundos_visibles_activos'=>$r['active_seconds'],
                'previo'=>$old?['exposiciones'=>$old['views'],'con_activacion'=>$old['actions'],
                    'tasa_pct'=>an_rate($old)]:null,
                'cambio_pp'=>$old?round(an_rate($r)-an_rate($old),2):null
            ];
        }
        $out['cortes'][]=$slice;
    }
    audit($agent?'medicion.lectura_tecnica':'medicion.exportar','ci.analitica.1 '.implode(' ',$week));
    if (ob_get_length()) ob_clean();
    header('Content-Type: application/json; charset=utf-8');
    header('Content-Disposition: attachment; filename="ci-semana-'.$week[0].'.json"');
    echo json_encode($out,JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES|JSON_THROW_ON_ERROR);
    exit;
}
function analitica_informe(): never {
    if (!an_site() || !empty($_COOKIE) || !empty($_SERVER['QUERY_STRING']) ||
        ($_SERVER['REQUEST_METHOD']??'')!=='GET') abort_http(404);
    $control=an_config();
    if (empty($control['reader_hash']) || empty($control['enabled'])) abort_http(404);
    $auth=$_SERVER['HTTP_AUTHORIZATION']??$_SERVER['REDIRECT_HTTP_AUTHORIZATION']??'';
    try {throttle('web.report',20);} catch (DomainException $e) {abort_http(429);}
    if (!preg_match('~^Bearer (ci-report-[a-f0-9]{64})$~D',$auth,$matches)
        || !hash_equals($control['reader_hash'],an_sign($matches[1]))) abort_http(403);
    an_export(1,true);
}
function an_change(?array $control): ?string {
    global $db;
    $action=$_POST['accion']??null;
    if ($action==='instalar') {
        foreach (explode(';',file_get_contents(__DIR__.'/analitica.sql')) as $part)
            if (trim($part)!=='') $db->exec($part);
        if (!an_config()) throw new RuntimeException();
        audit('medicion.instalar','v'.AN_VERSION);
        $_SESSION['flash']='Tablas listas. Se conservó el estado de la medición.';
        redirect_to(AN_HOME);
    }
    if (!$control || !in_array($action,['activar','pausar','emitir','revocar','exportar'],true)) abort_http(400);
    if ($action==='exportar') an_export(an_offset($_POST['semana']??''),false);
    if (($_POST['revision']??null)!==(string)$control['revision'])
        throw new DomainException('La configuración cambió. Vuelve a consultar el panel antes de continuar.');
    if ($action==='activar' && ($_POST['aprobacion']??'')!=='si')
        throw new DomainException('Se requiere la aprobación del aviso y del tratamiento de datos antes de activar la medición.');
    if ($action==='activar' && $control['enabled']) abort_http(400);
    if ($action!=='activar' && !$control['enabled']) abort_http(400);
    $secret=$action==='emitir'?'ci-report-'.bin2hex(random_bytes(32)):null;
    $db->beginTransaction();
    $update=q('UPDATE web_measurement SET enabled=?,reader_hash=?,approved_notice=?,revision=revision+1 WHERE id=1 AND revision=?',
        [(int)($action!=='pausar'),$secret?an_sign($secret):null,AN_NOTICE,$control['revision']]);
    if (!$update->rowCount()) throw new DomainException('La configuración cambió. Vuelve a intentarlo.');
    audit('medicion.'.$action,'r'.($control['revision']+1).' aviso '.AN_NOTICE);
    $db->commit();
    if ($secret) return $secret;
    $_SESSION['flash']=match($action){
        'activar'=>'Medición habilitada para quienes acepten. La lectura técnica sigue apagada.',
        'pausar'=>'Medición pausada. Se invalidaron los envíos pendientes y las claves de lectura.',
        'revocar'=>'Clave de lectura revocada.'
    };
    redirect_to(AN_HOME);
}
function an_offset($value): int {
    if (!is_string($value) || !preg_match('/^(?:[1-9]|[1-4][0-9]|5[0-2])$/D',$value)) abort_http(400);
    return (int)$value;
}
function an_number($n,int $digits=0): string {
    return number_format((float)$n,$digits,',','.');
}
function an_week_options(int $offset): void {
    for ($i=1;$i<=52;$i++)
        echo '<option value="'.$i.'"'.($i===$offset?' selected':'').'>'.an_period(an_week($i)).'</option>';
}
function an_options(array $options,string $selected): void {
    foreach ($options as $key=>$value) {
        echo '<option value="'.h($key).'"'.($key===$selected?' selected':'').'>'.h($value).'</option>';
    }
}
function an_choice(string $param,array $available): string {
    $value=$_GET[$param]??'';
    return is_string($value) && isset($available[$value])?$value:(string)array_key_first($available);
}
function an_grid(array $cells,int $max,string $title): void {
    ?><figure><figcaption><?=h($title)?></figcaption>
    <?php if (!$cells): ?><p class="muted">Sin celdas publicables en este periodo.</p>
    <?php else: ?><div class="an-grid" role="img" aria-label="Cuadrícula de 24 columnas y 12 filas. Datos en la tabla de celdas.">
    <?php for ($idx=0;$idx<288;$idx++):
        $n=(int)($cells[$idx]??0);
        $label=$n?'Fila '.(intdiv($idx,24)+1).' · Columna '.($idx%24+1).' · '.an_number($n).' pulsaciones':'Sin datos publicables';
        ?><span title="<?=h($label)?>" class="an-c<?=$n?(int)ceil(5*$n/$max):0?>"></span><?php endfor; ?>
    </div><?php endif; ?></figure><?php
}

function an_panel(int $offset): void {
    $week=an_week($offset);
    $previous=an_week($offset+1);
    $byRoute=[];
    foreach (q("SELECT route,layout_id,viewport,SUM(views) AS total FROM web_metrics
            WHERE day_co BETWEEN ? AND ? AND zone_key='_'
            GROUP BY route,layout_id,viewport HAVING SUM(views)>=".AN_MIN."
            ORDER BY route,total DESC,layout_id,viewport",$week) as $record) {
        $byRoute[$record['route']][$record['layout_id']][$record['viewport']]=AN_WIDTHS[$record['viewport']];
    }
    $route=an_choice('pagina',$byRoute);
    $versions=$byRoute[$route]??[];
    $layout=an_choice('version',$versions);
    $widths=$versions[$layout]??[];
    $width=an_choice('ancho',$widths);
    ?><section class="panel" id="cortes">
    <h2>Interacción por página</h2>
    <p class="muted">Semanas completas de lunes a domingo en Colombia. Cada página, diseño y ancho requiere al menos <?=AN_MIN?> vistas. La semana en curso está excluida.</p>
    <form method="get" action="<?=AN_HOME?>#cortes" class="an-filter">
      <label>Semana<select name="semana"><?php an_week_options($offset);?></select></label>
      <?php if ($byRoute): ?>
      <label>Página<select name="pagina"><?php an_options(array_combine(array_keys($byRoute),array_keys($byRoute)),$route);?></select></label>
      <label>Diseño<select name="version"><?php an_options(array_combine(array_keys($versions),array_keys($versions)),$layout);?></select></label>
      <label>Ancho inicial<select name="ancho"><?php an_options($widths,$width);?></select></label>
      <?php endif; ?>
      <button>Consultar</button>
    </form>
    <?php if (!$byRoute): ?>
      <p class="an-empty">Aún no hay grupos con suficiente muestra para esta semana. Prueba otro periodo. La falta de datos no significa que nadie visitara el sitio.</p>
    </section><?php return; endif;
    $slice=[$route,$layout,$width];
    $key=implode('|',$slice);
    $rows=an_rows($week,$slice)[$key];
    $prior=an_rows($previous,$slice)[$key]??[];
    $totals=$rows['_'];
    unset($rows['_']);
    uasort($rows,static fn($a,$b)=>$b['views']<=>$a['views']);
    $zone=an_choice('zona',$rows);
    $args=['semana'=>$offset,'pagina'=>$route,'version'=>$layout,'ancho'=>$width];
    ?>
    <p class="muted">Cada consulta muestra las combinaciones disponibles. Si una deja de existir, se presenta la primera que cumple el mínimo.</p>
    <div class="an-kpi">
      <div><span>Vistas recibidas</span><b><?=an_number($totals['views'])?></b></div>
      <div><span>Tiempo activo medio</span><b><?=an_number($totals['active_seconds']/$totals['views'],1)?> s</b></div>
      <div><span>Alcanzaron el final</span><b><?=an_number($totals['s100']*100/$totals['views'],1)?> %</b></div>
      <div><span>Zonas con muestra</span><b><?=count($rows)?></b></div>
    </div>
    <h3>Profundidad de lectura</h3>
    <?php foreach (AN_SCROLL as $pct):
        $count=$totals['s'.$pct]; $rate=100*$count/$totals['views'];?>
      <div class="an-depth"><span><?=$pct?> %</span><meter min="0" max="100" value="<?=$rate?>" aria-label="Alcance al <?=$pct?> %"></meter>
      <span><?=an_number($count)?> · <?=an_number($rate,1)?> %</span></div>
    <?php endforeach; ?>
    <p class="muted">El desplazamiento indica hasta dónde llegó la pantalla. Puede incluir un salto directo a una sección.</p>
    </section>
    <?php if (!$rows): ?><div class="panel">Ninguna zona reunió <?=AN_MIN?> exposiciones. Aún no hay mapa para este corte.</div>
    <?php return; endif; ?>
    <section class="panel"><h2>Zonas y acciones</h2>
    <p>Elige una zona para ver su mapa. El cambio compara la tasa de interacción con la semana del <?=an_period($previous)?>, en puntos porcentuales.</p>
    <div class="table-scroll" role="region" tabindex="0" aria-label="Detalle de las zonas">
    <table><thead><tr><th scope="col">Zona</th><th scope="col">Exposiciones</th><th scope="col">Con acción</th>
      <th scope="col">Tasa</th><th scope="col">Cambio</th><th scope="col">Clics</th><th scope="col">Toques</th>
      <th scope="col">Teclado</th><th scope="col">Repeticiones</th><th scope="col">Segundos activos</th></tr></thead><tbody>
    <?php foreach ($rows as $id=>$r):
        $delta=isset($prior[$id])?an_rate($r)-an_rate($prior[$id]):null;
        $link=AN_HOME.'?'.http_build_query($args+['zona'=>$id]).'#mapa';?>
      <tr<?=$zone===$id?' class="an-selected"':''?>>
      <th scope="row"><a href="<?=h($link)?>"<?=$zone===$id?' aria-current="true"':''?>><?=h($id)?></a></th>
      <td><?=an_number($r['views'])?></td><td><?=an_number($r['actions'])?></td><td><?=an_number(an_rate($r),2)?> %</td>
      <td><?=$delta===null?'Sin base':($delta>0?'+':'').an_number($delta,2).' pp'?></td>
      <?php foreach (['mouse_hits','touches','keyboard_hits','repeat_groups','active_seconds'] as $idcol): ?>
      <td><?=an_number($r[$idcol])?></td><?php endforeach; ?></tr>
    <?php endforeach;?></tbody></table></div>
    <p class="muted">Los clics se atribuyen a la zona identificada más cercana. La tasa cuenta una sola activación posterior a la exposición por zona y vista. Las pulsaciones anteriores sí aparecen en sus conteos.</p>
    </section>
    <?php $cutoff=date('Y-m-d',strtotime('-90 days'));
    $cur=$week[0]>=$cutoff?an_cells($week,$slice,$zone):[];
    $old=isset($prior[$zone]) && $previous[0]>=$cutoff?an_cells($previous,$slice,$zone):[];
    $max=(int)max([1,...array_values($cur),...array_values($old)]);?>
    <section class="panel" id="mapa"><div class="row"><h2>Mapa de clics y toques</h2><a href="#cortes">Cambiar filtros</a></div>
      <p><strong><?=h($zone)?></strong> · <?=h($route)?> · <?=h(AN_WIDTHS[$width])?> · Diseño <?=h($layout)?></p>
      <p class="muted">Posiciones relativas dentro de la zona. La esquina superior izquierda es la fila 1, columna 1. Cada celda necesita <?=AN_MIN?> pulsaciones. El gris incluye celdas sin muestra suficiente.</p>
      <?php if ($previous[0]<$cutoff): ?><p class="muted">El mapa se omite cuando su semana completa no cabe dentro de los 90 días de conservación.</p><?php endif; ?>
      <div class="grid"><?php an_grid($cur,$max,an_period($week)); an_grid($old,$max,an_period($previous));?></div>
      <?php if ($cur||$old): ?><div class="an-legend">Menos <?php for ($i=1;$i<=5;$i++): ?><i class="an-c<?=$i?>"></i><?php endfor; ?> Más · Máximo <?=an_number($max)?></div>
      <details><summary>Consultar conteos por celda</summary>
      <div class="table-scroll" role="region" tabindex="0" aria-label="Conteos por celda"><table><thead><tr>
      <th>Fila</th><th>Columna</th><th>Semana elegida</th><th>Semana anterior</th></tr></thead><tbody>
      <?php for ($i=0;$i<288;$i++): if (!isset($cur[$i])&&!isset($old[$i])) continue; ?>
      <tr><td><?=intdiv($i,24)+1?></td><td><?=$i%24+1?></td><td><?=isset($cur[$i])?an_number($cur[$i]):'—'?></td>
      <td><?=isset($old[$i])?an_number($old[$i]):'—'?></td></tr>
      <?php endfor; ?></tbody></table></div></details>
      <?php endif;?>
      <?php $trend=q("SELECT day_co, SUM(views) AS views, SUM(actions) AS actions FROM web_metrics
          WHERE day_co BETWEEN ? AND ? AND route=? AND layout_id=? AND viewport=? AND zone_key=?
          GROUP BY day_co HAVING SUM(views)>=".AN_MIN." ORDER BY day_co",[...$week,...$slice,$zone])->fetchAll();?>
      <h3>Tendencia diaria</h3>
      <?php if (count($trend)!==7): ?><p class="muted">El desglose se habilita solo si los siete días tienen <?=AN_MIN?> exposiciones o más en esta zona.</p>
      <?php else: foreach ($trend as $day): ?>
      <div class="an-depth"><span><?=date('d/m',strtotime($day['day_co']))?></span>
      <meter min="0" max="100" value="<?=an_rate($day)?>" aria-label="Tasa de interacción"></meter>
      <span><?=an_number($day['actions'])?> / <?=an_number($day['views'])?> · <?=an_number(an_rate($day),1)?> %</span></div>
      <?php endforeach; endif; ?>
    </section><?php
}

function analitica_admin(): void {
    global $user;
    if (($user['role']??'')!=='admin') abort_http(403);
    if (!an_site()) {echo '<p>Los informes están disponibles en la administración del sitio principal.</p>';return;}
    if (function_exists('mapa_panel')) {
        if (isset($_POST['mapa_accion'])) {
            if ($_SERVER['REQUEST_METHOD']!=='POST' || empty($_SESSION['csrf']) || !is_string($_POST['_csrf']??null)
                || !hash_equals($_SESSION['csrf'],$_POST['_csrf'])) abort_http(403);
            mapa_admin_post();
        }
        mapa_panel();
        echo '<h2>Analítica detallada con consentimiento</h2><p>El tiempo activo, la profundidad de lectura y las interacciones por sección requieren una autorización adicional. Este control es independiente del mapa agregado.</p>';
    }
    $control=an_config();
    $issued=null;
    if ($_SERVER['REQUEST_METHOD']==='POST') {
        if (empty($_SESSION['csrf']) || !is_string($_POST['_csrf']??null)
            || !hash_equals($_SESSION['csrf'],$_POST['_csrf'])) abort_http(403);
        $issued=an_change($control);
        $control=an_config();
    }
    $offset=an_offset($_GET['semana']??'1');
    ?><link rel="stylesheet" href="/assets/analitica.css?v=270101"><div class="ci-ana">
    <?php if (!$control): ?>
      <section class="panel"><h2>Medición apagada</h2>
      <p>Prepara el almacenamiento de estadísticas agregadas. La preparación mantiene apagados tanto la captura como el acceso técnico.</p>
      <form method="post" action="<?=AN_HOME?>"><?=csrf()?><button name="accion" value="instalar">Preparar tablas</button></form>
      </section></div>
    <?php return; endif;
    an_cleanup();
    $enabled=(bool)$control['enabled'];
    $hidden=csrf().'<input type="hidden" name="revision" value="'.(int)$control['revision'].'">';?>
    <?php if ($issued): ?><section role="status" class="panel"><h2>Clave de lectura emitida</h2>
      <p>Solo se muestra una vez. Guárdala en el gestor de secretos del servicio autorizado.</p>
      <p><code><?=h($issued)?></code></p><p><a href="<?=AN_HOME?>">Cerrar y ocultar la clave</a></p></section><?php endif; ?>
    <section class="panel">
      <h2>Medición <?=$enabled?'encendida':'apagada'?></h2>
      <p>Solo en páginas públicas habilitadas y después de aceptar. Quedan fuera los formularios, las vistas privadas y los registros de PQRS.</p>
      <form method="post" action="<?=AN_HOME?>"><?=$hidden?>
      <?php if ($enabled): ?>
        <p class="muted">Pausar invalida los envíos pendientes y la clave de lectura. Los informes previos siguen disponibles en el panel.</p>
        <button class="secondary" name="accion" value="pausar">Pausar medición</button>
      <?php else: ?>
        <label><input type="checkbox" required name="aprobacion" value="si"> Confirmo que la política de privacidad y el aviso de medición fueron aprobados para esta finalidad.</label>
        <button name="accion" value="activar">Activar con consentimiento</button>
      <?php endif;?></form>
    </section>
    <?php an_panel($offset);?>
    <section class="panel">
      <h2>Informe para análisis</h2>
      <p>Descarga todas las páginas y zonas con muestra suficiente de una semana completa. Incluye metodología y comparación con la semana previa. Excluye claves, consultas, celdas e información de personas.</p>
      <form method="post" action="<?=AN_HOME?>" class="row"><?=csrf()?>
      <label>Semana<select name="semana"><?php an_week_options($offset);?></select></label>
      <button class="secondary" name="accion" value="exportar">Descargar JSON</button></form>
      <?php if ($enabled): ?>
      <details><summary>Lectura automática · <?=empty($control['reader_hash'])?'apagada':'habilitada'?></summary>
      <p>Solo la última semana cerrada. Autoriza una aplicación de lectura mediante <code>GET /api/analitica/informe</code> y el encabezado <code>Authorization: Bearer &lt;clave&gt;</code>. Sin cookies ni parámetros. Cada acceso aceptado queda en actividad.</p>
      <form method="post" action="<?=AN_HOME?>" class="row"><?=$hidden?>
        <button class="secondary" name="accion" value="emitir"><?=empty($control['reader_hash'])?'Emitir clave de lectura':'Reemplazar clave anterior'?></button>
        <?php if (!empty($control['reader_hash'])): ?><button name="accion" value="revocar">Revocar lectura</button><?php endif; ?>
      </form></details>
      <?php endif; ?>
    </section>
    <details class="panel"><summary>Cómo interpretar la medición</summary>
      <p>Una vista corresponde a un resumen enviado al ocultar o abandonar una página. Se intenta medir el 100 % de las vistas autorizadas. No representa personas únicas. Si el navegador impide el envío, la vista no se cuenta.</p>
      <p>Una exposición exige un segundo continuo con al menos la mitad de la zona visible, limitada al tamaño de pantalla. El tiempo activo cuenta hasta 30 segundos sin interacción. Varias zonas pueden coincidir en pantalla.</p>
      <p>La repetición agrupa tres clics o toques en dos segundos en una misma zona. Puede señalar dificultad y requiere validar la causa. Las acciones de teclado no generan posición.</p>
      <p>Se descartan los permisos de envío después de una hora. La limpieza de celdas anteriores a 90 días y de resúmenes anteriores a 13 meses se hace por lotes durante la recepción o consulta de métricas.</p>
    </details></div><?php
}
