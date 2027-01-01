<?php
declare(strict_types=1);
require_once __DIR__.'/ic_fuentes.php';
require_once __DIR__.'/indexnow.php';
require_once __DIR__.'/bing.php';

const IC_VIEWS=['visibilidad'=>'Visibilidad','demanda'=>'Demanda','comportamiento'=>'Comportamiento',
    'conversion'=>'Conversión','seo'=>'Oportunidades SEO','acciones'=>'Recomendaciones',
    'ia'=>'Visibilidad IA','salud'=>'Salud de indexación'];
const IC_STATES=['lista'=>'En revisión','aprobada'=>'Aprobada','hecha'=>'Aplicada','omitida'=>'Descartada'];
function ic_fmt($value,int $dec=0,string $unit=''): string {
    return $value===null?'—':number_format((float)$value,$dec,',','.').$unit;
}
function ic_url(string $view,array $dates=[],array $extra=[]): string {
    return IC_HOME.'?'.http_build_query(['vista'=>$view]+($dates?['desde'=>$dates[0],'hasta'=>$dates[1]]:[])+$extra);
}
function ic_link(string $view,string $label,array $dates=[]): string {
    return '<a href="'.h(ic_url($view,$dates)).'">'.h($label).'</a>';
}
function ic_get(string $key,string $default=''): string {
    if (!isset($_GET[$key])) return $default;
    if (!is_string($_GET[$key])) abort_http(400);
    return trim($_GET[$key]);
}
function ic_prior(array $dates): array {
    [$from,$to]=array_map('gsc_date',$dates);
    $days=$from->diff($to)->days+1;
    return [$from->modify("-$days days")->format('Y-m-d'),$from->modify('-1 day')->format('Y-m-d')];
}
function ic_delta($current,$prior,string $unit='',int $d=0): string {
    if ($current===null || $prior===null) return 'Sin comparación';
    $v=round($current-$prior,$d);
    return ($v>0?'+':'').ic_fmt($v,$d,$unit).' vs. periodo anterior';
}
function ic_kpis(array $items): void {
    echo '<dl class="ic-kpis">';
    foreach ($items as [$item,$value,$context]) echo '<div><dt>'.h($item).'</dt><dd>'.h($value).'</dd><dd>'.h($context).'</dd></div>';
    echo '</dl>';
}
function ic_data(string $caption,array $columns,array $rows,string $blank='Sin registros para este periodo.'): void {
    if(!$rows){echo '<p class="ic-empty">'.h($blank).'</p>';return;}
    if(count($columns)>3)echo '<p class="ic-hint">Desliza la tabla para ver las demás columnas.</p>';
    echo '<div class="ic-table" role="region" aria-label="'.h($caption).'" tabindex="0"><table><caption>'.h($caption).'</caption><thead><tr>';
    foreach($columns as $col) echo '<th scope="col">'.h($col).'</th>';
    echo '</tr></thead><tbody>';
    foreach ($rows as $row) {
        echo '<tr>';
        foreach ($row as $i=>$val) echo $i===0?'<th scope="row">'.h($val).'</th>':'<td>'.h($val).'</td>';
        echo '</tr>';
    }
    echo '</tbody></table></div>';
}
function ic_open(string $view,array $dates=[],bool $file=false): string {
    return '<form method="post" action="'.h(ic_url($view,$dates)).'"'.($file?' enctype="multipart/form-data"':'').'>'.csrf();
}
function ic_filter(string $view,array $dates,array $status): void {
    $google=in_array($view,['visibilidad','acciones','seo'],true);
    ?><form class="ic-filter" method="get" action="<?=IC_HOME?>">
      <input type="hidden" name="vista" value="<?=h($view)?>">
      <label>Desde<input type="date" required name="desde" value="<?=h($dates[0])?>"></label>
      <label>Hasta<input type="date" required name="hasta" value="<?=h($dates[1])?>"></label>
      <button>Consultar</button>
      <?php foreach ([7,28] as $n) {
          $range=null;
          if ($google) foreach ($status['periods'] as $p) {
              if(gsc_date($p['start'])->diff(gsc_date($p['end']))->days+1===$n){$range=[$p['start'],$p['end']];break;}
          }
          $now=new DateTimeImmutable('today',new DateTimeZone('America/Bogota'));
          echo ic_link($view,$n.' días',$range??[$now->modify('-'.($n-1).' days')->format('Y-m-d'),$now->format('Y-m-d')]);
      }?>
    </form><p class="muted"><?= $google?'Búsqueda web en horario del Pacífico. Cada informe corresponde a un intervalo exacto.':(in_array($view,['salud','ia'],true)?'Fechas exactas del informe de Bing. Las inspecciones de Google muestran el último estado disponible.':'Fechas de Colombia, incluidos ambos días.') ?> Hasta 93 días.</p><?php
}
function ic_google_setup(array $oauth): void {
    $state=$oauth['state'];
    if($state==='unreadable') {
        echo '<p role="alert">El servidor no pudo leer la conexión cifrada. Revisa la configuración privada antes de retirar los datos de acceso.</p>';
    } elseif($state==='revoked') {
        echo '<p role="alert">La autorización de Google venció o se revocó. Vuelve a conectar la cuenta para reanudar la sincronización diaria.</p>';
    }
    if(!$oauth['can_manage']) {
        if($state!=='connected') echo '<p class="muted">El administrador institucional gestiona la conexión con Google. Puedes consultar los informes guardados e importar archivos CSV.</p>';
        return;
    }
    if($state==='missing') { ?>
        <div class="ic-setup">
          <div>
            <h3>1. Registra la dirección de retorno</h3>
            <p>En Google Cloud, abre el proyecto <strong><?=h(GSC_PROJECT)?></strong> y crea un cliente OAuth 2.0 de tipo «Aplicación web». Registra esta dirección como único URI de redireccionamiento autorizado.</p>
            <code tabindex="0" dir="ltr"><?=h(GSC_CALLBACK)?></code>
          </div>
          <div>
            <h3>2. Guarda el cliente web</h3>
            <?=ic_open('visibilidad',[],true)?>
              <input type="hidden" name="MAX_FILE_SIZE" value="32768">
              <label>JSON del cliente web · hasta 32 KiB<input type="file" name="cliente" accept=".json,application/json" required aria-describedby="ic-json"></label>
              <p id="ic-json" class="muted">Usa el archivo que descargaste al crear el cliente OAuth. Las claves de cuentas de servicio no sirven para esta conexión.</p>
              <button name="accion" value="oauth_cliente">Guardar cliente</button>
            </form>
          </div>
        </div>
    <?php }
    if(in_array($state,['ready','missing','revoked'],true)) { ?>
        <div class="ic-authorize">
          <div>
            <h3><?=$state==='missing'?'3. ':''?>Autoriza la lectura</h3>
            <p id="ic-authorize-help"><?php if($state==='missing') echo 'Guarda el cliente para habilitar el botón. '; ?>En Google, elige <strong><?=h(GSC_ADMIN)?></strong>. El panel solo consultará datos de Search Console para cicentro.com.co.</p>
          </div>
          <?=ic_open('visibilidad')?>
            <button name="accion" value="oauth_conectar" aria-describedby="ic-authorize-help" <?=$state==='missing'?'disabled':''?>>Conectar con Google</button>
          </form>
        </div>
    <?php }
}
function ic_google_manage(array $oauth): void {
    if(!$oauth['can_manage'] || (!$oauth['has_client'] && !$oauth['has_grant'])) return;
    $grant=$oauth['has_grant'];
    $label=$grant?'Desconectar Google':'Retirar cliente';
    ?><details class="ic-remove">
        <summary><?=h($label)?></summary>
        <p><?php if($grant && $oauth['state']==='unreadable'){ ?>Se eliminarán la autorización y el cliente web guardados en el panel. Conservaremos los informes. Retira también el permiso en tu cuenta de Google para revocar el acceso.<?php }elseif($grant){ ?>Se detendrá la sincronización. El panel solicitará a Google revocar el acceso y eliminará la autorización local. El cliente web y los informes se conservarán.<?php }else{ ?>Se retirarán los datos del cliente de este panel. Los informes y el cliente en Google Cloud se conservarán. Para volver a conectar, tendrás que cargar el archivo JSON.<?php }?></p>
        <?=ic_open('visibilidad')?>
          <label><input type="checkbox" name="confirmar" value="1" required>Confirmo que quiero <?=$grant?'desconectar Google':'retirar el cliente web del panel'?>.</label>
          <button class="secondary" name="accion" value="<?=$grant?'oauth_desconectar':'oauth_retirar'?>"><?=h($label)?></button>
        </form>
    </details><?php
}
function ic_google_panel(array $status,array $dates,array $g): void {
    $control=q('SELECT * FROM ic_control WHERE id=1')->fetch();
    $oauth=$status['oauth'];
    $state=match($oauth['state']){
        'missing'=>'Falta el cliente web','ready'=>'Pendiente de autorización','connected'=>'Conectado · Solo lectura',
        'revoked'=>'Renueva el acceso',default=>'Revisar conexión'
    };
    ?><section class="panel ic-connect" id="google" aria-labelledby="ic-google">
      <div class="ic-split"><h2 id="ic-google">Google Search Console</h2><span class="ic-pill" data-state="<?=h($oauth['state'])?>"><?=h($state)?></span></div>
      <?php if(isset($_SESSION['ic_google_flash'])){
          echo '<p role="status" class="notice">'.h($_SESSION['ic_google_flash']).'</p>';
          unset($_SESSION['ic_google_flash']);
      } ?>
      <p class="ic-load">
        <strong>cicentro.com.co</strong>
        <span>Última carga <span class="ic-date"><?=h($status['synced_at']??'pendiente')?></span></span>
        <span>Proceso diario <span class="ic-date"><?=h($control['last_job']??'sin registro')?></span></span>
      </p>
      <?php if($g['start']): ?><p class="muted">Fuente del periodo <?=h($g['source']==='csv'?'CSV':($g['source']==='api'?'API':'Apps Script'))?> · Cargado <span class="ic-date"><?=h($g['updated_at'])?></span></p><?php endif;?>
      <?php if($oauth['state']==='connected' && $oauth['by']): ?>
        <p class="muted">Conexión autorizada en el panel por <?=h($oauth['by'])?><?php if($oauth['connected_at']): ?> · <span class="ic-date"><?=h($oauth['connected_at'])?></span><?php endif;?></p>
      <?php endif;
      ic_google_setup($oauth);
      if($status['configured'] && ($status['error'] || $control['last_message'])) echo '<p role="'.($status['error']?'alert':'status').'">'.h($status['error']?:$control['last_message']).'</p>'; ?>
      <div class="ic-links">
        <?php if($status['configured']) echo ic_open('visibilidad').'<button name="accion" value="sincronizar">Sincronizar ahora</button></form>';?>
        <a href="<?=IC_GOOGLE?>performance/search-analytics?resource_id=<?=rawurlencode(GSC_SITE)?>" target="_blank" rel="noopener" aria-label="Abrir rendimiento en Google (nueva pestaña)">Abrir rendimiento en Google</a>
        <a href="<?=IC_GOOGLE?>sitemaps?resource_id=<?=rawurlencode(GSC_SITE)?>" target="_blank" rel="noopener" aria-label="Revisar el mapa (nueva pestaña)">Revisar el mapa</a>
      </div>
      <?php if($status['periods']): ?><details><summary>Periodos disponibles (<?=count($status['periods'])?>)</summary><div class="ic-links">
       <?php foreach ($status['periods'] as $p) echo ic_link('visibilidad',an_period([$p['start'],$p['end']]).' · '.strtoupper($p['source']),[$p['start'],$p['end']]);?>
      </div></details><?php endif;?>
      <details id="importar"><summary>Importar informe CSV de Google</summary>
        <p>Exporta el rendimiento web de esta propiedad sin filtros adicionales. Descomprime el ZIP y carga por separado Fechas, Consultas y Páginas, con el mismo periodo. Cada archivo reemplaza su propio desglose. Los totales requieren Fechas.</p>
        <?=ic_open('visibilidad',[],true)?>
        <div class="ic-filter"><input type="hidden" name="MAX_FILE_SIZE" value="2097152">
          <label>Primer día<input type="date" name="inicio" required value="<?=h($dates[0])?>"></label>
          <label>Último día<input type="date" name="fin" required value="<?=h($dates[1])?>"></label>
          <label>CSV de hasta 2 MB<input type="file" name="archivo" required accept=".csv,text/csv"></label>
          <button name="accion" value="csv">Importar CSV</button>
        </div></form>
      </details>
      <?php ic_google_manage($oauth); ?>
    </section><?php
}
function ic_visibility(array $g,array $previous,array $status,array $dates,array $index): void {
    ic_google_panel($status,$dates,$g);
    $t=$g['totals'];$prior=$previous['totals'];
    $cards=[];
    foreach(['impressions'=>['Impresiones',0,''],'clicks'=>['Clics',0,''],'ctr'=>['CTR',2,' %'],'position'=>['Posición media',1,'']] as $key=>[$name,$dec,$unit]){
        $v=$t[$key]??null;$p=$prior[$key]??null;
        if($key==='ctr'){
            $v=empty($t['impressions'])?null:$v*100;
            $p=empty($prior['impressions'])?null:$p*100;
        }
        $cards[]=[$name,ic_fmt($v,$dec,$unit),ic_delta($v,$p,$key==='ctr'?' pp':'',$dec)];
    }
    ic_kpis($cards);
    if(!$t) echo '<p class="ic-empty">Sin totales de Google para estas fechas. Selecciona un periodo disponible o importa el CSV de fechas.</p>';
    else echo '<p class="muted">Comparación con '.h(an_period(ic_prior($dates))).'. Google informó '.count($g['days']).' días. Las consultas visibles pueden omitir búsquedas por privacidad.</p>';
    if($g['limited']) echo '<p class="muted">Desglose parcial por límites de filas o exclusión de datos privados.</p>';
    if($g['days']){
        $max=max(1,max(array_column($g['days'],'impressions')));
        echo '<section class="panel"><h2>Impresiones por día</h2><div class="ic-chart" aria-hidden="true">';
        foreach ($g['days'] as $r) echo '<span title="'.h($r['day'].' · '.$r['impressions']).'" style="height:'.round(100*$r['impressions']/$max,2).'%"></span>';
        echo '</div><div class="ic-split"><small>'.h($g['days'][0]['day']).'</small><small>'.h($g['days'][count($g['days'])-1]['day']).'</small></div><details><summary>Ver cifras diarias</summary>';
        ic_search_table($g['days'],'day','Fecha');
        echo '</details></section>';
    }
    foreach (['queries'=>['query','Consultas'],'pages'=>['page','Páginas'],'pairs'=>['pair','Búsqueda y página de destino']] as $name=>[$key,$title]){
        if(!$g[$name]) continue;
        echo '<section class="panel"><h2>'.h($title).'</h2>';
        ic_search_table($g[$name],$key,$title);
        echo '</section>';
    }
    $control=q('SELECT * FROM ic_control WHERE id=1')->fetch();
    ?><section class="panel"><div class="ic-split"><h2>Indexación del sitio</h2><a href="/sitemap.xml">Ver mapa XML</a></div>
      <p><strong><?=$index['total']?> páginas en el mapa actual.</strong> De las inspecciones de los últimos 14 días, <?=$index['indexed']?> figuran indexadas, <?=$index['excluded']?> sin indexar y <?=$index['unknown']?> sin resultado concluyente.</p>
      <p class="muted">Última lectura del mapa por Google según la API · <?=h($control['last_map']??'Pendiente')?>. URL enviadas · <?=ic_fmt($control['reported'])?>. Enviar una página no confirma su indexación.</p>
      <details><summary>Consultar el estado de cada dirección</summary><?php
      $rows=[];
      foreach($index['rows'] as $row)$rows[]=[$row['path'],['indexed'=>'Indexada','excluded'=>'Sin indexar','unknown'=>'Por verificar'][$row['state']],$row['coverage']??'—',$row['checked_at']??'—'];
      ic_data('Páginas del mapa',['Dirección','Estado','Detalle de Google','Consulta en Colombia'],$rows);
      ?></details></section><?php
    bing_compare($dates,$g);
}
function ic_search_table(array $data,string $key,string $title): void {
    $rows=[];
    foreach($data as $r) $rows[]=[$key==='pair'?$r['query'].' → '.$r['page']:$r[$key],ic_fmt($r['impressions']),ic_fmt($r['clicks']),ic_fmt($r['ctr']*100,2,' %'),ic_fmt($r['position'],1)];
    ic_data($title,[$title,'Impresiones','Clics','CTR','Posición'],$rows);
}

function ic_sales_table(string $caption,array $items,bool $demand=false): void {
    $cols=[$caption];
    if($demand) $cols[]='Interés total';
    $cols=array_merge($cols,['Solicitudes','Propuesta enviada','Ganadas','Cierre','Valor registrado (COP)']);
    $rows=[];
    foreach ($items as $r) $rows[]=array_merge([$r['nombre']],$demand?[ic_fmt($r['interes'])]:[],[
        ic_fmt($r['solicitudes']),ic_fmt($r['propuesta']),ic_fmt($r['ganada']),ic_fmt($r['tasa'],1,' %'),ic_fmt($r['cop'])]);
    ic_data($caption,$cols,$rows);
}
function ic_commercial(array $sales,array $prior,array $dates,bool $demand): void {
    global $db;
    $t=$sales['total'];$p=$prior['total'];
    if(!$sales['disponible']){echo '<p class="ic-empty">El registro comercial aún no está disponible.</p>';return;}
    ic_kpis([
        ['Solicitudes',ic_fmt($t['solicitudes']),ic_delta($t['solicitudes'],$p['solicitudes'])],
        ['Ganadas',ic_fmt($t['ganada']),ic_delta($t['ganada'],$p['ganada'])],
        ['Cierre',ic_fmt($t['tasa'],1,' %'),'Ganadas sobre solicitudes'],
        ['Valor ganado · COP',ic_fmt($t['cop']),$t['con_valor'].' de '.$t['ganada'].' con valor registrado']
    ]);
    ?><p class="muted">Solicitudes creadas en el periodo, por estado actual. Comparación con <?=h(an_period(ic_prior($dates)))?>. El importe acordado puede diferir del valor facturado o recaudado.</p><?php
    if($demand) {
        ?><section class="panel"><h2>Servicios que piden las empresas</h2><p class="muted">El interés incluye líneas adicionales. Cada solicitud y su importe cuentan una sola vez en la línea principal.</p>
        <?php ic_sales_table('Servicio',$sales['servicios'],true);?></section>
        <section class="panel"><h2>Demanda por sector</h2><?php ic_sales_table('Sector',$sales['sectores']);?></section><?php
        echo ic_link('conversion','Ver los canales de origen y el cierre',$dates);
        return;
    }
    ?><section class="panel"><div class="ic-split"><h2>Estado de las solicitudes</h2><a href="/admin/solicitudes">Gestionar solicitudes →</a></div>
      <p class="muted">Cada barra corresponde a una etapa actual. Una solicitud ganada solo cuenta en «Ganada».</p>
      <div class="ic-bars"><?php foreach (LEADS_STAGES as $key=>$text) { ?>
        <div><span><?=h($text)?></span><meter min="0" max="<?=max(1,$t['solicitudes'])?>" value="<?=$t[$key]?>"></meter><strong><?=ic_fmt($t[$key])?></strong></div>
      <?php } ?></div>
      <?php if($t['sin_etapa']) echo '<p>Sin etapa registrada · '.ic_fmt($t['sin_etapa']).'</p>';?>
    </section><section class="panel"><h2>Cómo nos conocieron</h2>
      <p>Con canal declarado · <?=$t['atribuidas']?> de <?=$t['solicitudes']?>. La respuesta «Google» puede incluir anuncios o resultados orgánicos. No identifica una búsqueda individual.</p>
      <?php ic_sales_table('Canal',$sales['fuentes']);?>
      <h3>Página anterior a la cotización</h3>
      <p class="muted">Solo si el cliente autorizó compartirla. Pudo visitar otras páginas antes.</p>
      <?php ic_sales_table('Página',$sales['paginas']);?>
    </section><?php
    if(!$t['ganada']) return;
    $last=(int)ceil($t['ganada']/20);
    $current=max(1,min($last,(int)ic_get('pagina','1')));
    ?><section class="panel"><h2>Valor de negocios ganados</h2>
    <p>Registra el valor acordado en pesos colombianos enteros. Para cambiar un importe, escribe el valor completo.</p>
    <?php foreach(ic_valores_ganadas($db,...[...$dates,$current]) as $sale){
        $ref=$sale['referencia'];
        echo ic_open('conversion',$dates);?>
        <div class="ic-filter">
          <a href="/admin/solicitudes?ref=<?=h($ref)?>"><?=h($ref)?></a>
          <input type="hidden" name="referencia" value="<?=h($ref)?>">
          <input type="hidden" name="revision" value="<?=$sale['revision']?>">
          <label>Valor en COP<input name="pesos" type="text" inputmode="numeric" maxlength="15" required pattern="[1-9][0-9]{0,14}" value="<?=h($sale['cop']??'')?>"></label>
          <button name="accion" value="valor">Guardar valor</button>
          <?php if($sale['cop']!==null):?><details><summary>Retirar valor</summary><button name="accion" value="retirar" class="secondary" formnovalidate>Confirmar retiro</button></details><?php endif;?>
        </div></form>
    <?php }
    if($last>1) {
        echo '<div class="ic-links">';
        foreach(['Anterior'=>$current-1,'Siguiente'=>$current+1] as $caption=>$n)
            if($n>=1 && $n<=$last) echo '<a href="'.h(ic_url('conversion',$dates,['pagina'=>$n])).'">'.$caption.'</a>';
        echo '</div>';
    }
    ?></section><?php
}
function ic_actions(array $behavior,array $dates): void {
    $heat=mapa_resumen($dates);
    echo '<section class="panel"><div class="ic-split"><h2>Primeros clics por página</h2><span class="ic-pill">Mapa agregado '.(mapa_activo()?'activo':'pausado').'</span></div>';
    echo '<p>Cuenta el primer clic o toque en una zona pública por carga. Solo muestra celdas de 20 o más pulsaciones en semanas completas ya cerradas, de lunes a domingo. El recuento no identifica visitantes.</p>';
    echo '<div class="ic-links"><a href="/admin/analitica#mapa-publico">Abrir mapa de calor →</a></div>';
    ic_data('Mapa agregado',['Página','Clics en celdas visibles'],array_map(static fn($r)=>[$r['route'],ic_fmt($r['actions'])],$heat),'Ninguna celda alcanza aún el mínimo en las semanas cerradas de este intervalo.');
    echo '</section>';
    $rows=$behavior['rows'];
    $v=array_sum(array_column($rows,'views'));
    $s=array_sum(array_column($rows,'seconds'));
    $a=array_sum(array_column($rows,'actions'));
    $deep=array_sum(array_column($rows,'scrolled'));
    ?><section class="panel"><div class="ic-split"><h2>Lectura y tiempo de actividad</h2>
        <span class="ic-pill">Detalle <?=$behavior['enabled']?'activo':'pausado'?></span></div>
      <p>Solo semanas completas y con consentimiento. Se omiten formularios, PQRS y espacios privados. Cada grupo de página, diseño y pantalla necesita al menos <?=AN_MIN?> vistas. Un visitante puede generar varias vistas.</p>
      <div class="ic-links"><a href="/admin/analitica">Configurar la medición detallada →</a></div>
    </section><?php
    if($v) ic_kpis([['Vistas',ic_fmt($v),'Grupos con muestra suficiente'],['Acciones',ic_fmt($a),'En zonas con suficiente muestra'],
        ['Tiempo activo',ic_fmt($s/$v,1,' s'),'Promedio por vista'],['Alcance del 75 %',ic_fmt(100*$deep/$v,1,' %'),'Vistas con ese desplazamiento']]);
    $list=[];
    foreach($rows as $r) $list[]=[$r['route'],ic_fmt($r['views']),ic_fmt($r['actions']),ic_fmt($r['seconds']/$r['views'],1,' s'),ic_fmt(100*$r['scrolled']/$r['views'],1,' %'),ic_fmt($r['repeats'])];
    echo '<section class="panel"><h2>Comportamiento por página</h2>';
    ic_data('Uso por página',['Página','Vistas','Acciones','Tiempo activo por vista','Llegó al 75 %','Repeticiones'],$list,'Todavía no hay suficientes vistas consentidas en el periodo.');
    echo '</section>';
}
function ic_brand(string $text): bool {
    return (bool)preg_match('~\bc[ .]*i[ .]*centro\b~iu',$text);
}
function ic_opportunities(array $g,array $prev): array {
    $out=[];$before=array_column($prev['queries'],null,'query');
    $routes=[];
    foreach($g['pairs'] as $pair) if (!isset($routes[$pair['query']])) $routes[$pair['query']]=$pair['page'];
    foreach ($g['queries'] as $r){
        $term=$r['query'];$why=[];$priority=0;
        if($r['impressions']<20)continue;
        if($r['position']>=4 && $r['position']<=15){$why[]='Posición 4 a 15';$priority+=2;}
        if($r['position']!==null && $r['position']<=12 && $r['ctr']<0.02){$why[]='CTR bajo';$priority+=2;}
        $old=$before[$term]['clicks']??null;
        if($old>=5 && $r['clicks']<=$old*.7){$why[]='Caída de clics';$priority+=3;}
        if(!$priority)continue;
        $intent=ic_brand($term)?'Marca':(preg_match('~proveedor|cotiz|compra|distribu|suministr|contrat|mayorista|instalaci|para obra~iu',$term)?'Compra probable':'Otra consulta');
        $out[]=$r+['route'=>$routes[$term]??'','why'=>implode(' · ',$why),'intent'=>$intent,
            'score'=>$priority+($intent==='Compra probable'?3:0),'prev'=>$old];
    }
    usort($out,static fn($a,$b)=>($b['score']<=>$a['score'])?:($b['impressions']<=>$a['impressions']));
    return $out;
}
function ic_seo(array $opps,array $g,array $dates): void {
    $rows=[];$brands=0;
    foreach($g['queries'] as $term) if(ic_brand($term['query'])) $brands++;
    foreach($opps as $r) $rows[]=[$r['query'],$r['intent'],$r['route']?:'Sin vínculo',$r['why'],ic_fmt($r['impressions']),ic_fmt($r['clicks']),ic_fmt($r['prev']),ic_fmt($r['ctr']*100,1,' %'),ic_fmt($r['position'],1)];
    ?><section class="panel"><div class="ic-split"><h2>Consultas para revisar</h2><?=ic_link('acciones','Ver recomendaciones →',$dates)?></div>
      <p>Consultas visibles · <?=count($g['queries'])?>. Con mención de la marca · <?=$brands?>. Las señales de compra son hipótesis basadas en el texto.</p>
      <?php ic_data('Oportunidades de búsqueda',['Búsqueda','Intención','Destino','Señal','Impresiones','Clics','Clics previos','CTR','Pos.'],$rows,$g['queries']?'Ninguna consulta supera los umbrales de revisión.':'Faltan las consultas de Google para este periodo.');?>
      <details><summary>Cómo se priorizan</summary>
        <p>Mínimo de 20 impresiones. Se revisan posiciones medias entre 4 y 15, CTR inferior al 2 % entre las primeras 12 posiciones o pérdidas de al menos el 30 % frente a cinco clics previos o más. Las consultas con señales de compra tienen prioridad adicional.</p>
        <p>El destino es la página con más clics de los pares que Google comunicó. Si solo hay CSV individuales, no se infiere la relación entre consulta y página.</p>
      </details>
    </section><?php echo ic_link('visibilidad','Consultar el rendimiento completo',$dates);
    bing_seo($dates);
}

function ic_advice(array $opps,array $sales,array $index,array $behavior,array $status,array $dates): array {
    $list=[];
    $add=static function(string $title,string $why,string $next,string $path,string $kpi,string $owner) use (&$list,$dates){
        $id=substr(hash('sha256',json_encode([$title,$path,$dates])),0,32);
        $list[$id]=['review_id'=>$id,'title'=>$title,'evidence'=>mb_substr(an_period($dates).' · '.$why,0,460),
            'recommendation'=>$next,'target_route'=>$path,'kpi'=>$kpi,'owner_role'=>$owner,'state'=>'lista','rev'=>0];
    };
    foreach ($index['rows'] as $r) if($r['state']==='excluded'){
        $add('Verificar una exclusión del índice',$r['coverage']??'Google informó una exclusión.',
            'Inspecciona en Google la URL canónica y el permiso de indexación. Si la página debe ser pública, corrige la causa y valida el resultado.',
            $r['path'],'Cambio de estado en la próxima inspección','Administración web');
        if(count($list)>=3) break;
    }
    if (!$status['periods']) $add('Obtener el primer informe de búsquedas','Todavía no hay periodos con información de rendimiento.',
        'Importa desde Google los CSV de consultas, páginas y fechas del mismo periodo o activa la conexión privada.','/','Periodos disponibles','Analítica');
    foreach(array_slice($opps,0,4) as $r){
        $why=mb_substr($r['query'],0,145).' · '.ic_fmt($r['impressions']).' impresiones · CTR '.ic_fmt(100*$r['ctr'],1,' %').' · posición '.ic_fmt($r['position'],1);
        $next=!$r['route']?'En Google, filtra por la consulta y abre Páginas para identificar el destino antes de editar.':
            ($r['ctr']<.02?'Contrasta el título y la descripción con la consulta. Precisa el servicio y qué necesita el comprador para cotizar.':
             'Comprueba si el contenido responde a la consulta, añade una respuesta concreta y enlaza el servicio desde la guía sectorial pertinente.');
        $add('Revisar «'.mb_substr($r['query'],0,108).'»',$why,$next,$r['route'],'Clics y CTR a 28 días','Comunicaciones');
    }
    foreach(array_slice(bing_opportunities($dates),0,3) as $r){
        $add('Bing · '.mb_substr($r['query'],0,105),$r['why'].' · '.ic_fmt($r['impressions']).' impresiones · '.ic_fmt($r['clicks']).' clics',
            'Identifica en Bing la página de destino. Aclara la oferta, su cobertura y el siguiente paso para cotizar antes de medir de nuevo.',
            '/','Clics de Bing y cotizaciones con origen declarado','Comunicaciones');
    }
    $t=$sales['total'];
    $missing=$t['ganada']-$t['con_valor'];
    if($missing>0)$add('Completar el valor de los negocios ganados',$missing.' negocios ganados sin valor.',
        'Contrasta cada referencia con la propuesta aceptada y registra el valor en Conversión.','/cotizar/','Ganadas con valor registrado','Comercial');
    if ($t['recibida']>0) $add('Revisar solicitudes por atender',$t['recibida'].' solicitudes continúan en Recibida.',
        'Revisa con Comercial cuáles requieren una llamada y actualiza su estado en Solicitudes.','/cotizar/','Solicitudes recibidas sin gestionar','Comercial');
    foreach($behavior['rows'] as $r) if($r['repeats']>=5){
        $add('Comprobar los clics repetidos',$r['repeats'].' grupos de clics repetidos sobre '.$r['views'].' vistas con consentimiento.',
            'Abre el mapa por dispositivo. Prueba los controles de esa zona con teclado y pantalla táctil antes de cambiar su diseño.',
            $r['route'],'Repeticiones por vista a 28 días','Experiencia web');
        break;
    }
    return $list;
}
function ic_review(array $suggestions,array $dates): void {
    $saved=q('SELECT * FROM ic_review ORDER BY changed_at DESC LIMIT 100')->fetchAll();
    $pending=array_diff_key($suggestions,array_column($saved,null,'review_id'));
    ?><section class="panel"><h2>Recomendaciones para revisar</h2>
    <p>Las reglas del panel detectan señales en los datos disponibles. Aquí también puedes registrar una propuesta del agente a partir de su informe semanal. Aprobar una acción no modifica el sitio.</p>
    <details><summary>Registrar una propuesta del agente</summary><?=ic_open('acciones',$dates)?>
    <div class="stack">
      <label>Qué cambiar<input name="titulo" required maxlength="150"></label>
      <label>Página del sitio<select name="ruta"><?php foreach(ic_paths() as $path) echo '<option>'.h($path).'</option>'; ?></select></label>
      <label>Evidencia sin datos personales<textarea required name="motivo" maxlength="400"></textarea></label>
      <label>Acción propuesta<textarea required name="propuesta" maxlength="550"></textarea></label>
      <label>Indicador de éxito<input name="kpi" required maxlength="130"></label>
      <label>Equipo responsable<input name="equipo" required maxlength="50"></label>
      <button name="accion" value="proponer">Enviar a revisión</button>
    </div></form></details></section>
    <?php if(!$pending && !$saved)echo '<p class="ic-empty">No hay propuestas pendientes ni señales suficientes en este periodo.</p>';
    foreach([...array_values($pending),...$saved] as $i=>$row) {
        $id=$row['review_id']; $rev=(int)$row['rev'];
        if($i===count($pending))echo '<h2>Historial de decisiones</h2><p class="muted">Últimas 100 decisiones, incluidos otros periodos.</p>';
        ?><article class="panel">
        <div class="ic-split"><h3><?=h($row['title'])?></h3><span class="ic-pill"><?=h($rev?IC_STATES[$row['state']]:'Sugerencia')?></span></div>
        <p class="muted"><?=h($row['evidence'])?></p>
        <p><?=h($row['recommendation'])?></p>
        <?php if($row['target_route']): ?><a href="<?=h($row['target_route'])?>"><?=h($row['target_route'])?></a><?php endif;?>
        <p><strong><?=h($row['owner_role'])?></strong> · <?=h($row['kpi'])?></p>
        <?php if($rev) echo '<p class="muted">Actualizada el '.h($row['changed_at']).'</p>';?>
        <?=ic_open('acciones',$dates)?><div class="ic-filter">
          <input type="hidden" name="idea" value="<?=h($id)?>"><input type="hidden" name="revision" value="<?=$rev?>">
          <label>Decisión<select name="estado"><?php foreach(IC_STATES as $s=>$label) if($s!=='hecha'||$row['state']==='aprobada'||$row['state']==='hecha') echo '<option value="'.$s.'"'.($s===$row['state']?' selected':'').'>'.$label.'</option>'; ?></select></label>
          <button name="accion" value="decision">Guardar decisión</button>
        </div></form></article><?php
    }
}
function ic_record(array $a,string $state): void {
    q('INSERT INTO ic_review(review_id,title,evidence,recommendation,target_route,kpi,owner_role,state,rev,changed_at) VALUES (?,?,?,?,?,?,?,?,1,NOW())',
        [$a['review_id'],$a['title'],$a['evidence'],$a['recommendation'],$a['target_route'],$a['kpi'],$a['owner_role'],$state]);
}
function ic_post(string $view,array $dates,array $ideas): never {
    global $db;
    $action=field('accion');
    if ($view==='visibilidad' && str_starts_with($action,'oauth_')) gsc_oauth_post($action);
    $target=ic_url($view,$dates);
    $msg='Cambios guardados.';
    if ($view==="visibilidad" && in_array($action,["bwt_connect","bwt_sync","bwt_forget"],true)){
        if(!gsc_oauth_manage())abort_http(403);
        throttle("bwtsync",5);
        $msg=bwt_sync($action==="bwt_connect"?trim(field("bing_key")):null,$action==="bwt_forget");
        audit("inteligencia.".$action,"web");
    } else
    if ($action==='sincronizar' && $view==='visibilidad'){
        throttle('syncgoogle',3);
        $msg=ic_sync();
        $target=IC_HOME;
        audit('inteligencia.sincronizar','web');
    } elseif($action==='bing' && in_array($view,['visibilidad','ia','salud'],true)){
        throttle('bingcsv',15);
        $count=bing_upload($view,$dates);
        audit('inteligencia.bing',field('tipo').' '.implode('/',$dates));
        $msg='Informe de Bing guardado. Filas importadas · '.$count;
    } elseif($action==='csv' && $view==='visibilidad'){
        $window=[field('inicio'),field('fin')];
        gsc_upload($_FILES['archivo']??[],...$window);
        audit('inteligencia.csv',implode('/',$window));
        $target=ic_url('visibilidad',$window);
        $msg='Informe de Google importado. Ya puedes revisar el periodo seleccionado.';
    } elseif($action==='proponer' && $view==='acciones'){
        $values=[];
        foreach(['titulo'=>150,'motivo'=>400,'propuesta'=>550,'kpi'=>130,'equipo'=>50] as $key=>$max) {
            $v=trim(field($key));
            if($v==='' || mb_strlen($v)>$max || !mb_check_encoding($v,'UTF-8'))throw new DomainException('Completa los datos de la propuesta.');
            $values[$key]=$v;
        }
        if(!in_array(field('ruta'),ic_paths(),true))abort_http(400);
        $id=bin2hex(random_bytes(16));
        $db->beginTransaction();
        ic_record(['review_id'=>$id,'title'=>$values['titulo'],'evidence'=>an_period($dates).' · '.$values['motivo'],
            'recommendation'=>$values['propuesta'],'target_route'=>field('ruta'),'kpi'=>$values['kpi'],'owner_role'=>$values['equipo']],'lista');
        audit('inteligencia.proponer',$id);
        $db->commit();
    } elseif($action==='decision' && $view==='acciones'){
        $id=field('idea'); $state=field('estado'); $rev=field('revision');
        if(!preg_match('~^[a-f0-9]{32}$~D',$id)||!isset(IC_STATES[$state])||!ctype_digit($rev)) abort_http(400);
        $db->beginTransaction();
        $prior=q('SELECT rev,state FROM ic_review WHERE review_id=? FOR UPDATE',[$id])->fetch();
        if((string)($prior['rev']??0)!==$rev || (!$prior && !isset($ideas[$id]))) throw new DomainException('La recomendación cambió. Recarga la vista para consultar la nueva versión.');
        if($state==='hecha' && !in_array($prior['state']??'',['aprobada','hecha'],true)) throw new DomainException('Aprueba la propuesta antes de marcarla como aplicada.');
        if(!$prior)ic_record($ideas[$id],$state);
        else q('UPDATE ic_review SET state=?, rev=rev+1,changed_at=NOW() WHERE review_id=?',[$state,$id]);
        audit('inteligencia.decision.'.$state,$id);
        $db->commit();
        $msg='Decisión guardada. La publicación del sitio sigue igual.';
    } elseif(in_array($action,['valor','retirar'],true) && $view==='conversion'){
        $value=field('pesos');
        if(!ctype_digit(field('revision')) || ($action==='valor' && !preg_match('~^[1-9][0-9]{0,14}$~D',$value)))throw new DomainException('Escribe el importe en pesos enteros, sin signos ni separadores.');
        $db->beginTransaction();
        ic_valor_guardar($db,field('referencia'),$action==='valor'?(int)$value:null,(int)field('revision'));
        audit('inteligencia.'.$action,field('referencia'));
        $db->commit();
    } else abort_http(400);
    $_SESSION['ic_flash']=$msg;
    redirect_to($target);
}
function ic_admin(): void {
    global $db,$user;
    if(($user['role']??null)!=='admin'||!an_site())abort_http(403);
    gsc_authorize();
    $view=ic_get('vista','visibilidad');
    if(!isset(IC_VIEWS[$view]))abort_http(404);
    $post=$_SERVER['REQUEST_METHOD']==='POST';
    if ($post && (empty($_SESSION['csrf']) || !hash_equals($_SESSION['csrf'],field('_csrf')))) abort_http(403);
    if(!ic_ready()){
        if($post && field('accion')==='instalar'){
            ic_install();audit('inteligencia.instalar','v'.IC_SCHEMA);redirect_to(IC_HOME);
        }
        echo '<section class="panel"><h2>Preparar inteligencia comercial</h2><p>Conservaremos las solicitudes existentes y las preferencias de medición.</p>'.ic_open('visibilidad').'<button name="accion" value="instalar">Preparar panel</button></form></section>';
        return;
    }
    $status=gsc_status();
    $today=new DateTimeImmutable('today',new DateTimeZone('America/Bogota'));
    $latest=in_array($view,['visibilidad','seo','acciones'],true)?($status['periods'][0]??[]):[];
    $dates=[ic_get('desde',$latest['start']??$today->modify('-27 days')->format('Y-m-d')),ic_get('hasta',$latest['end']??$today->format('Y-m-d'))];
    gsc_range(...$dates);
    if ($dates[0]<'2000-01-01') throw new DomainException('Selecciona un periodo desde el año 2000.');
    $before=ic_prior($dates);
    if(in_array($view,['visibilidad','seo','acciones'],true)){
        $g=gsc_report(...$dates);$previous=gsc_report(...$before);
        if ($view!=='seo') $index=ic_index();
        if ($view!=='visibilidad')$opps=ic_opportunities($g,$previous);
    }
    if(in_array($view,['demanda','conversion','acciones','ia'],true)) $sales=ic_metricas($db,...$dates);
    if(in_array($view,['comportamiento','acciones'],true)) $behavior=ic_behavior($dates);
    $ideas=$view==='acciones'?ic_advice($opps,$sales,$index,$behavior,$status,$dates):[];
    if($post)ic_post($view,$dates,$ideas);
    ?><div class="ic"><div class="ic-split"><h2><?=h(IC_VIEWS[$view])?></h2><a href="/admin/solicitudes">Ver solicitudes →</a></div>
    <nav class="ic-nav" aria-label="Inteligencia comercial"><?php foreach (IC_VIEWS as $key=>$title){
        echo '<a href="'.h(ic_url($key,$dates)).'"'.($view===$key?' aria-current="page"':'').'>'.h($title).'</a>';
    }?></nav>
    <?php if(isset($_SESSION['ic_flash'])) {echo '<p role="status" class="notice">'.h($_SESSION['ic_flash']).'</p>';unset($_SESSION['ic_flash']);}
    ic_filter($view,$dates,$status);
    match ($view){
        'visibilidad'=>ic_visibility($g,$previous,$status,$dates,$index),
        'demanda','conversion'=>ic_commercial($sales,ic_metricas($db,...$before),$dates,$view==='demanda'),
        'comportamiento'=>ic_actions($behavior,$dates),
        'seo'=>ic_seo($opps,$g,$dates),
        'ia'=>bing_ai($dates,$sales),
        'salud'=>bing_health($dates),
        'acciones'=>ic_review($ideas,$dates)
    };
    echo '</div>';
}
