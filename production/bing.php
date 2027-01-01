<?php
declare(strict_types=1);

/** Informes agregados y separados por dimensión. No combinar consultas y citas. */
const BING_TYPES=[
    'queries'=>['Consultas de búsqueda','Consulta,Clics,Impresiones,Posición media'],
    'pages'=>['Páginas citadas por IA','URL,Citas'],
    'prompts'=>['Consultas de apoyo de IA','Consulta,Citas'],
    'index'=>['Estado del índice de Bing','URL,Estado']
];
function bing_label(string $s): string {
    return trim(preg_replace('/[^a-z0-9]+/',' ',strtr(mb_strtolower($s),
        ['á'=>'a','é'=>'e','í'=>'i','ó'=>'o','ú'=>'u','ü'=>'u'])));
}
function bing_parse(string $kind,string $csv,array $paths): array {
    gsc_check(isset(BING_TYPES[$kind]),'Elige el tipo de informe.');
    gsc_check(strlen($csv)<=2097152 && mb_check_encoding($csv,'UTF-8') && !str_contains($csv,"\0"),
        'Selecciona un CSV en UTF-8 de hasta 2 MB.');
    $csv=trim(preg_replace('/^\xEF\xBB\xBF/','',$csv));
    $head=explode("\n",$csv,2)[0];
    $sep=str_contains($head,"\t")?"\t":(str_contains($head,';')?';':',');
    $stream=fopen('php://memory','w+b');
    try {
        fwrite($stream,$csv);rewind($stream);
        $titles=fgetcsv($stream,0,$sep,'"','');
        gsc_check($titles && count($titles)<=30,'Revisa los encabezados de tu CSV.');
        $columns=[];
        foreach ($titles as $i=>$title){
            $key=match(bing_label((string)$title)){
                'keyword','keywords','query','queries','search query','consulta','consultas','palabra clave','palabras clave',
                'grounding query','grounding queries','consulta de apoyo','consultas de apoyo'=>'query',
                'page','pages','url','pagina','paginas','cited page','cited pages','cited url','cited urls','pagina citada','page url'=>'page',
                'clicks','clics','total clicks'=>'clicks',
                'impressions','impresiones','total impressions'=>'impressions',
                'posicion media','posicion promedio','average position','avg position','avg pos','position','posicion'=>'position',
                'citations','total citations','citation count','citation frequency','citas','total de citas','citas totales','recuento de citas'=>'citations',
                'estado','status','index status','estado de indexacion','indexation status'=>'state',
                default=>null
            };
            if($key===null) continue;
            gsc_check(!isset($columns[$key]),'Hay encabezados repetidos.');
            $columns[$key]=$i;
        }
        $required=match($kind){
            'queries'=>['query','clicks','impressions'],
            'index'=>['page','state'],
            'pages'=>['page','citations'],
            'prompts'=>['query','citations']
        };
        gsc_check(!array_diff($required,array_keys($columns)),'Revisa las columnas del archivo. Formato esperado · '.BING_TYPES[$kind][1]);
        $out=[];$seen=[];
        while(($line=fgetcsv($stream,0,$sep,'"',''))!==false){
            if($line===[null])continue;
            $n=count($out)+1;
            gsc_check($n<=2000 && count($line)===count($titles),'Se permiten hasta 2.000 filas del mismo ancho que el encabezado.');
            $get=static fn(string $name)=>trim((string)$line[$columns[$name]]);
            $id=$required[0];$value=$get($id);
            if ($id==='query'){
                $value=gsc_query($value);
                gsc_check($value!==null,"Dato $n. Excluye consultas sensibles, vacías o con formato de fórmula.");
            } else {
                $value=gsc_page(str_starts_with($value,'/')?rtrim(GSC_SITE,'/').$value:$value);
                gsc_check($value!==null && in_array($value,$paths,true),"Dato $n. Usa una URL canónica del mapa público vigente, sin parámetros.");
            }
            $unique=mb_strtolower($value);
            gsc_check(!isset($seen[$unique]),"Dato $n. Agrupa las filas por consulta o página antes de importar.");
            $seen[$unique]=true;
            $row=[$id=>$value];
            if($kind==='index'){
                $row['state']=match(bing_label($get('state'))){
                    'indexed','indexada','indexado','en el indice'=>'indexed',
                    'not indexed','no indexada','no indexado','sin indexar'=>'excluded',
                    'unknown','desconocida','desconocido','pendiente'=>'unknown',
                    default=>throw new DomainException("Dato $n. Usa Indexada, Sin indexar o Pendiente.")
                };
            } elseif ($kind==='queries'){
                $c=gsc_csv_count($get('clicks'));$i=gsc_csv_count($get('impressions'));
                gsc_check($c<=$i,"Dato $n. Hay más clics que impresiones.");
                $pos=isset($columns['position'])?str_replace(',','.',$get('position')):'';
                gsc_check($pos==='' || (preg_match('/^[0-9]{1,6}(?:\.[0-9]+)?$/D',$pos) && (float)$pos>=1),
                    "Dato $n. Revisa la posición media o deja el campo vacío.");
                $row+=['clicks'=>$c,'impressions'=>$i,'ctr'=>$i?$c/$i:null,'position'=>$pos===''?null:(float)$pos];
            } else $row['citations']=gsc_csv_count($get('citations'));
            $out[]=$row;
        }
        gsc_check((bool)$out,'El archivo no contiene datos.');
        $sort=$kind==='queries'?'impressions':'citations';
        if($kind!=='index')usort($out,static fn($a,$b)=>$b[$sort]<=>$a[$sort]);
        return $out;
    } finally {fclose($stream);}
}

function bing_store(string $kind,string $from,string $to,string $csv,string $source='csv'): int {
    gsc_authorize();gsc_range($from,$to);
    gsc_check($from>='2000-01-01' && in_array($source,['api','csv'],true),'Revisa el periodo de origen.');
    $rows=bing_parse($kind,$csv,ic_paths());
    bing_prepare();
    return bing_write($kind,$from,$to,$rows,$source);
}
function bing_prepare(): void {
    q("CREATE TABLE IF NOT EXISTS ic_bing (
        kind VARCHAR(12) CHARACTER SET ascii NOT NULL, from_day DATE NOT NULL,to_day DATE NOT NULL,
        origin VARCHAR(8) NOT NULL, payload MEDIUMTEXT NOT NULL, changed_at DATETIME NOT NULL,
        PRIMARY KEY(kind,from_day,to_day),KEY(changed_at)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");
 }
function bing_write(string $kind,string $from,string $to,array $rows,string $source): int {
    $data=json_encode($rows,JSON_THROW_ON_ERROR|JSON_UNESCAPED_SLASHES|JSON_UNESCAPED_UNICODE);
    q('DELETE FROM ic_bing WHERE changed_at < NOW() - INTERVAL 120 DAY');
    q('INSERT INTO ic_bing(kind,from_day,to_day,origin,payload,changed_at) VALUES(?,?,?,?,?,NOW())
        ON DUPLICATE KEY UPDATE origin=VALUES(origin),payload=VALUES(payload),changed_at=NOW()',[$kind,$from,$to,$source,$data]);
    return count($rows);
}
function bing_upload(string $view,array $dates): int {
    global $db;
    if($view==='ia' && field('tipo')==='ambas'){
        gsc_authorize();gsc_range(...$dates);
        $parts=[];
        foreach(['pages','prompts'] as $k){
            $f=$_FILES[$k]??[];
            gsc_check(($f['error']??-1)===UPLOAD_ERR_OK && is_string($f['name']) && str_ends_with(strtolower($f['name']),'.csv') &&
                is_uploaded_file($f['tmp_name']) && $f['size']<=2097152,'Selecciona ambos CSV de hasta 2 MB cada uno.');
            $parts[$k]=bing_parse($k,(string)file_get_contents($f['tmp_name'],false,null,0,2097153),ic_paths());
        }
        bing_prepare();
        $db->beginTransaction();
        try {
            $n=0;
            foreach($parts as $k=>$rows)$n+=bing_write($k,$dates[0],$dates[1],$rows,'csv');
            $db->commit();return $n;
        }catch(Throwable $e){if($db->inTransaction())$db->rollBack();throw $e;}
    }
    $file=$_FILES['archivo']??[];
    $kind=field('tipo');
    gsc_check(in_array($kind,match($view){'ia'=>['pages','prompts'],'salud'=>['index'],default=>['queries']},true),'Tipo de informe incorrecto.');
    gsc_check(($file['error']??-1)===UPLOAD_ERR_OK && is_string($file['name']) && str_ends_with(strtolower($file['name']),'.csv')
        && is_uploaded_file($file['tmp_name']) && $file['size']<=2097152,'Adjunta un CSV de Bing de hasta 2 MB.');
    return bing_store($kind,$dates[0],$dates[1],(string)file_get_contents($file['tmp_name'],false,null,0,2097153));
}
function bing_reports(array $dates): array {
    $out=[];
    try {
        $reports=q('SELECT * FROM ic_bing WHERE from_day=? AND to_day=? AND changed_at>=NOW()-INTERVAL 120 DAY',$dates);
    } catch(PDOException $e){if($e->getCode()==='42S02')return [];throw $e;}
    foreach($reports as $r){
        $out[$r['kind']]=['rows'=>json_decode($r['payload'],true,8,JSON_THROW_ON_ERROR),'date'=>$r['changed_at'],'origin'=>$r['origin']];
    }
    return $out;
}
function bing_form(string $view,array $dates,array $reports): void {
    $types=match($view){'ia'=>['pages','prompts'],'salud'=>['index'],default=>['queries']};
    $periods=[];
    try {
        $periods=q('SELECT DISTINCT from_day,to_day FROM ic_bing WHERE kind IN ('.implode(',',array_fill(0,count($types),'?')).')
          AND changed_at>=NOW()-INTERVAL 120 DAY ORDER BY to_day DESC,from_day DESC LIMIT 12',$types)->fetchAll();
    } catch(PDOException $e){if($e->getCode()!=='42S02')throw $e;}
    ?><section class="panel ic-connect"><div class="ic-split"><h2>Bing Webmaster Tools</h2><a href="https://www.bing.com/webmasters/" rel="noreferrer">Abrir Bing</a></div>
    <p>Propiedad <?=h(GSC_SITE)?> · <?=h(an_period($dates))?>. Cambia el intervalo antes de importar. Usa las fechas exactas de origen.</p>
    <?php foreach ($types as $kind) if (isset($reports[$kind])) echo '<p>'.h(BING_TYPES[$kind][0]).' · '.h(strtoupper($reports[$kind]['origin'])).' · '.h($reports[$kind]['date']).'</p>';?>
    <?php if($periods){echo '<div class="ic-links">';foreach($periods as $p){$d=[$p['from_day'],$p['to_day']];echo ic_link($view,an_period($d),$d);}echo '</div>';}?>
    <?php if($view==='ia'){ ?>
    <details><summary>Actualizar juntos los dos informes de IA</summary>
    <p>En Bing abre AI Performance y selecciona las mismas fechas del panel. Descarga las páginas citadas y las consultas de apoyo en CSV. Si falla algún archivo se conservan ambos informes anteriores. Los totales de ambas tablas se analizan por separado.</p>
    <?=ic_open($view,$dates,true)?><input type="hidden" name="tipo" value="ambas">
    <label>Páginas citadas · URL y citas<input name="pages" required type="file" accept=".csv"></label>
    <label>Consultas de apoyo · consulta y citas<input name="prompts" required type="file" accept=".csv"></label>
    <button name="accion" value="bing">Validar y actualizar ambos informes</button></form></details>
    <?php } ?>
    <details><summary>Importar informe de Bing en CSV</summary>
    <p>Verifica el sitio en Bing desde la propiedad de Google o con el método disponible. Confirma el mapa <a href="/sitemap.xml">sitemap.xml</a>. Selecciona la tabla de <?=match($view){'ia'=>'AI Performance','salud'=>'inspección de URL','rendimiento'=>'rendimiento',default=>'rendimiento de búsqueda'}?>. Exporta los datos agregados o prepara las columnas indicadas.</p>
    <?php foreach($types as $kind)echo '<p><strong>'.h(BING_TYPES[$kind][0]).'</strong> · <code>'.h(BING_TYPES[$kind][1]).'</code></p>';?>
    <?php if($view==='salud')echo '<p>Usa una fila por dirección y el estado verificado en Bing (Indexada, Sin indexar o Pendiente). Selecciona el día de inspección en ambas fechas para guardar un corte diario.</p>';?>
    <p>Hasta 2 MB y 2.000 filas, UTF-8, separadas por coma, punto y coma o tabulación. Una fila por consulta o URL pública. Omite los datos personales. Una nueva carga sustituye el mismo informe del mismo intervalo.</p>
    <?=ic_open($view,$dates,true)?><div class="ic-filter"><label>Informe<select name="tipo"><?php foreach($types as $kind)echo '<option value="'.$kind.'">'.h(BING_TYPES[$kind][0]).'</option>';?></select></label>
    <label>Archivo CSV<input type="file" name="archivo" accept=".csv,text/csv" required></label><button name="accion" value="bing">Importar en este periodo</button></div></form></details></section><?php
}

function bing_compare(array $dates,array $google): void {
    bwt_panel($dates);
    $reports=bing_reports($dates);
    $queries=$reports['queries']['rows']??[];
    echo '<section class="panel"><h2>Google y Bing por consulta</h2><p>Compara búsquedas visibles del mismo intervalo. Cada motor aplica sus propios filtros, límites y horarios. Una raya significa que falta el dato.</p>';
    $rows=[];
    $other=[];
    foreach ($google['queries'] as $term)$other[mb_strtolower($term['query'])]=$term;
    foreach ($queries as $term){
        $g=$other[mb_strtolower($term['query'])]??[];
        $rows[]=[$term['query'],ic_fmt($term['impressions']),ic_fmt($term['clicks']),
            $term['ctr']===null?'—':ic_fmt($term['ctr']*100,1,' %'),ic_fmt($term['position'],1),
            ic_fmt($g['impressions']??null),ic_fmt($g['clicks']??null),ic_fmt($g['position']??null,1)];
    }
    ic_data('Visibilidad de las consultas de Bing',['Consulta','Imp. Bing','Clics Bing','CTR Bing','Pos. Bing','Imp. Google','Clics Google','Pos. Google'],$rows,'Importa las consultas de Bing del mismo periodo para comparar.');
    echo '<div class="ic-links">'.ic_link('seo','Oportunidades SEO',$dates).ic_link('ia','Citas en respuestas de IA',$dates).ic_link('salud','Comparar indexación',$dates).'</div></section>';
    bing_form('visibilidad',$dates,$reports);
}
function bing_ai(array $dates,array $sales): void {
    $reports=bing_reports($dates);
    $prior=bing_reports(ic_prior($dates));
    $pages=$reports['pages']['rows']??[];
    $prompts=$reports['prompts']['rows']??[];
    $total=static fn(array $rows)=>$rows?array_sum(array_column($rows,'citations')):null;
    $cited=static fn(array $rows)=>$rows?count(array_filter($rows,static fn($r)=>$r['citations']>0)):null;
    $channels=array_filter($sales['fuentes'],static fn($r)=>in_array($r['id'],['copilot','ia'],true));
    $copilot=array_column($channels,null,'id')['copilot']??[];
    ic_kpis([
        ['Citas por página',ic_fmt($total($pages)),ic_delta($total($pages),$total($prior['pages']['rows']??[]))],
        ['Páginas citadas',ic_fmt($cited($pages)),'En la tabla importada'],
        ['Consultas de apoyo',ic_fmt($cited($prompts)),'Con citas registradas'],
        ['Solicitudes de Copilot',ic_fmt($copilot['solicitudes']??null),'Origen declarado']
    ]);
    echo '<section class="panel"><h2>Referencias a C.I. Centro en IA</h2><p>AI Performance agrupa citas de Microsoft Copilot, Bing y experiencias participantes. Las consultas de apoyo son términos usados para buscar fuentes. Los dos informes pueden solaparse. Una cita no prueba una visita, una recomendación ni una venta.</p>';
    foreach(['pages'=>'Página','prompts'=>'Consulta de apoyo'] as $kind=>$label){
        $key=$kind==='pages'?'page':'query';
        $comparison=array_column($prior[$kind]['rows']??[],'citations',$key);
        $rows=[];
        foreach($reports[$kind]['rows']??[] as $row){
            $term=$row[$key];$v=$row['citations'];
            $rows[]=[$term,ic_fmt($v),ic_fmt($comparison[$term]??null),ic_delta($v,$comparison[$term]??null)];
        }
        echo '<h3>'.h(BING_TYPES[$kind][0]).'</h3>';
        ic_data($label,[$label,'Citas','Periodo anterior','Variación'],$rows,'Falta importar esta tabla para el intervalo seleccionado.');
    }
    echo '</section><section class="panel"><h2>De la respuesta a la solicitud</h2><p>El comprador indica voluntariamente cómo nos encontró. Las respuestas históricas genéricas se mantienen separadas de Copilot.</p>';
    ic_sales_table('Origen declarado',$channels);
    echo ic_link('conversion','Ver conversión por canal',$dates).'</section>';
    bing_form('ia',$dates,$reports);
}
function bing_health(array $dates): void {
    $reports=bing_reports($dates);
    $index=ic_index();
    $bing=array_column($reports['index']['rows']??[],'state','page');
    $status=indexnow_status();
    $rows=[];$count=0;$pending=0;
    $labels=['indexed'=>'Indexada','excluded'=>'Sin indexar','unknown'=>'Por verificar'];
    foreach($index['rows'] as $r){
        $state=$bing[$r['path']]??'unknown';
        $count+=(int)($state==='indexed');$pending+=(int)($state==='unknown');
        $rows[]=[$r['path'],$labels[$r['state']],$labels[$state],$r['coverage']??'—',$r['checked_at']??'—',$r['crawled_at']??'—'];
    }
    ic_kpis([['Direcciones',$index['total'],'Mapa público actual'],['Google',$index['indexed'],'Indexadas · últimos 14 días'],
        ['Bing',ic_fmt($bing?$count:null),'Indexadas · corte elegido'],['IndexNow',ic_fmt($status['last_run']?$status['sent']:null),'URL en el último lote']]);
    echo '<section class="panel"><h2>Estado del rastreo</h2><p>IndexNow · '.h($status['status']).' · '.h((string)($status['last_run']??'Pendiente')).'. El envío de cambios no garantiza la indexación.</p>';
    echo '<p>Google mantiene '.$index['unknown'].' direcciones sin resultado concluyente. Bing tiene '.$pending.' por verificar y '.($index['total']-$count-$pending).' marcadas sin indexar en este corte. Una URL ausente del informe queda por verificar.</p>';
    echo '<p>Revisa las páginas comerciales pendientes en el inspector de cada buscador. Confirma la respuesta 200, el enlace canónico y los enlaces internos antes de pedir un nuevo rastreo.</p>';
    echo '<div class="ic-links"><a href="/sitemap.xml">Mapa XML</a><a href="/robots.txt">Permisos de rastreo</a><a href="https://search.google.com/search-console?resource_id=https%3A%2F%2Fcicentro.com.co%2F" rel="noreferrer">Search Console</a><a href="https://www.bingplaces.com/" rel="noreferrer">Perfil local en Bing Places</a></div>';
    ic_data('Comparación de cobertura',['URL','Google','Bing','Detalle de Google','Inspección de Google','Último rastreo Google'],$rows);
    echo '</section>';
    bing_form('salud',$dates,$reports);
}
function bing_opportunities(array $dates): array {
    $now=bing_reports($dates)['queries']['rows']??[];
    if(!$now)return [];
    $previous=bing_reports(ic_prior($dates))['queries']['rows']??[];
    return ic_opportunities(['queries'=>$now,'pairs'=>[]],['queries'=>$previous]);
}
function bing_seo(array $dates): void {
    $rows=[];
    foreach(bing_opportunities($dates) as $r)$rows[]=[$r['query'],$r['intent'],$r['why'],ic_fmt($r['impressions']),ic_fmt($r['clicks']),ic_fmt($r['position'],1)];
    echo '<section class="panel"><h2>Oportunidades en Bing</h2>';
    ic_data('Prioridades de Bing',['Consulta','Intención','Señal','Impresiones','Clics','Posición'],$rows,'Sin señales prioritarias. Comprueba si hay consultas de Bing en Visibilidad.');
    echo ic_link('visibilidad','Comparar consultas e importar Bing',$dates).'</section>';
}

// La API de rendimiento agrupa todas las verticales. El corte de consultas
// es semanal y no es comparable con una ventana arbitraria del CSV.
function bwt_read(): array {
    gsc_authorize();
    try {
        return q('SELECT * FROM ic_bwt_sync WHERE id=1')->fetch()?:[];
    } catch(PDOException $e){if($e->getCode()==='42S02')return [];throw $e;}
}
function bwt_fetch(string $method,#[SensitiveParameter] string $key): array {
    gsc_check(in_array($method,['GetRankAndTrafficStats','GetQueryStats'],true));
    $url='https://ssl.bing.com/webmaster/api.svc/json/'.$method.'?'.http_build_query(['siteUrl'=>GSC_SITE,'apikey'=>$key]);
    $ch=curl_init($url);
    $body='';
    curl_setopt_array($ch,[CURLOPT_CONNECTTIMEOUT=>5,CURLOPT_TIMEOUT=>16,CURLOPT_FOLLOWLOCATION=>false,
        CURLOPT_PROTOCOLS=>CURLPROTO_HTTPS,CURLOPT_HTTPHEADER=>['Accept: application/json'],
        CURLOPT_WRITEFUNCTION=>static function($ch,$buf)use(&$body){
            if(strlen($body)+strlen($buf)>12582912)return 0;
            $body.=$buf;return strlen($buf);
        }]);
    if(!curl_exec($ch)||curl_getinfo($ch,CURLINFO_HTTP_CODE)!==200)throw new RuntimeException('Bing no disponible.');
    $data=json_decode($body,true,16,JSON_THROW_ON_ERROR);
    if(!is_array($data['d']??null)||!array_is_list($data['d']))throw new RuntimeException('Respuesta de Bing inesperada.');
    return $data['d'];
}
function bwt_normalize(array $rows,bool $queries): array {
    $out=[];
    foreach($rows as $r){
        gsc_check(is_array($r)&&preg_match('~^/Date\((\d{12,13})([+-]\d{4})?\)/$~D',$r['Date']??'',$m)===1);
        $day=(new DateTimeImmutable('@'.intdiv((int)$m[1],1000)))->setTimezone(new DateTimeZone($m[2]??'UTC'))->format('Y-m-d');
        $v=['clicks'=>gsc_metric($r['Clicks']??null),'impressions'=>gsc_metric($r['Impressions']??null)];
        if(!$queries){gsc_check(!isset($out[$day]));$out[$day]=$v;continue;}
        gsc_check(is_string($r['Query']??null));
        $term=gsc_query($r['Query']);
        if($term===null)continue;
        $pos=gsc_metric($r['AvgImpressionPosition']??0,false);
        $out[$day][]=$v+['query'=>$term,'position'=>$pos>=1?$pos:null];
    }
    krsort($out);
    if($queries&&$out){
        $date=array_key_first($out);$items=$out[$date];
        usort($items,static fn($a,$b)=>$b['impressions']<=>$a['impressions']);
        return [$date=>array_slice($items,0,2000)];
    }
    return array_slice($out,0,190,true);
}
function bwt_sync(#[SensitiveParameter] ?string $candidate=null,bool $forget=false): string {
    gsc_authorize();
    if(PHP_SAPI!=='cli'||$candidate!==null||$forget)gsc_check(gsc_oauth_manage(),'Solo el administrador principal puede configurar Bing.');
    if($candidate===null&&!$forget&&!bwt_read())return 'Sin conexión.';
    gsc_check((int)q("SELECT GET_LOCK('cicentro.bwt.sync',0)")->fetchColumn()===1,'Ya hay una sincronización en curso.');
    try {
        if($candidate!==null){
            gsc_check((bool)preg_match('/^[A-Za-z0-9_-]{16,128}$/D',$candidate),'Revisa la clave de Bing Webmaster Tools.');
            q('CREATE TABLE IF NOT EXISTS ic_bwt_sync(id TINYINT PRIMARY KEY, sealed BLOB NOT NULL, report MEDIUMTEXT NOT NULL, synced DATETIME NOT NULL, failed DATETIME NULL) ENGINE=InnoDB');
        }
        $row=bwt_read();
        if($forget){if($row)q('DELETE FROM ic_bwt_sync WHERE id=1');return 'Conexión y datos automáticos retirados. Los CSV se conservan.';}
        if(!$row&&$candidate===null)return 'Sin conexión.';
        try {
            $key=$candidate??gsc_oauth_unseal(['revision'=>1,'status'=>'bing','sealed'=>$row['sealed']])['client_secret'];
            $days=bwt_normalize(bwt_fetch('GetRankAndTrafficStats',$key),false);
            $cuts=bwt_normalize(bwt_fetch('GetQueryStats',$key),true);
            $old=$row?json_decode($row['report'],true,12,JSON_THROW_ON_ERROR):[];
            $all=$days+($old['days']??[]);krsort($all);
            $weeks=$cuts+($old['cuts']??[]);krsort($weeks);
            $report=json_encode(['days'=>array_slice($all,0,190,true),'cuts'=>array_slice($weeks,0,4,true)],JSON_THROW_ON_ERROR|JSON_UNESCAPED_UNICODE);
            $sealed=gsc_oauth_seal(['client_id'=>'bing','client_secret'=>$key],1,'bing');
            q('INSERT INTO ic_bwt_sync(id,sealed,report,synced) VALUES(1,?,?,NOW()) ON DUPLICATE KEY UPDATE sealed=VALUES(sealed),report=VALUES(report),synced=NOW(),failed=NULL',[$sealed,$report]);
            return $days||$cuts?'Bing actualizado.':'Bing respondió sin datos nuevos. Se conservaron los cortes anteriores.';
        } catch(Throwable $e){
            if($row&&$candidate===null)q('UPDATE ic_bwt_sync SET failed=NOW() WHERE id=1');
            throw new DomainException('No se pudo consultar Bing. Comprueba la clave y la propiedad. Se conservó la configuración anterior.');
        }
    } finally {q("SELECT RELEASE_LOCK('cicentro.bwt.sync')");}
}
function bwt_panel(array $dates): void {
    $row=bwt_read();
    echo '<section class="panel ic-connect"><h2>Bing · sincronización diaria</h2>';
    if($row){
        echo '<p>Última lectura correcta · '.h($row['synced']).' (Bogotá)</p>';
        if($row['failed'])echo '<p role="alert">No se pudo actualizar el '.h($row['failed']).'. Se muestran las últimas cifras disponibles.</p>';
        $report=json_decode($row['report'],true,12,JSON_THROW_ON_ERROR);
        $days=array_filter($report['days'],fn($d)=>$d>=$dates[0]&&$d<=$dates[1],ARRAY_FILTER_USE_KEY);
        $i=array_sum(array_column($days,'impressions'));$c=array_sum(array_column($days,'clicks'));
        echo '<p>Bing incluye todas las verticales. Los días sin datos se excluyen del cálculo.</p>';
        if($days){
            echo '<p>'.count($days).' días informados · '.ic_fmt($i).' impresiones · '.ic_fmt($c).' clics · CTR '.ic_fmt($i?100*$c/$i:null,2,' %').'</p><details><summary>Tráfico diario</summary>';
            $rows=[];foreach($days as $day=>$r)$rows[]=[$day,ic_fmt($r['impressions']),ic_fmt($r['clicks'])];
            ic_data('Tráfico de Bing',['Fecha','Impresiones','Clics'],$rows);echo '</details>';
        }else echo '<p>Sin tráfico informado para este periodo.</p>';
        echo '<h3>Consultas principales · cortes semanales independientes del filtro</h3>';
        if(!$report['cuts'])echo '<p>Bing aún no informa consultas disponibles.</p>';
        foreach($report['cuts'] as $date=>$terms){
            echo '<details><summary>Corte de Bing · '.h($date).'</summary>';
            $rows=[];foreach($terms as $r)$rows[]=[$r['query'],ic_fmt($r['impressions']),ic_fmt($r['clicks']),ic_fmt($r['position'],1)];
            ic_data('Consultas',['Búsqueda','Impresiones','Clics','Posición media'],$rows);echo '</details>';
        }
    }else echo '<p>Conexión pendiente. Los informes CSV siguen disponibles.</p>';
    if(gsc_oauth_manage()){
        $form=ic_open('visibilidad',$dates);
        if($row)echo $form.'<button name="accion" value="bwt_sync">Sincronizar Bing ahora</button></form>';
        echo '<details><summary>'.($row?'Administrar conexión de Bing':'Conectar Bing').'</summary><p>En <a href="https://www.bing.com/webmasters/" rel="noreferrer">Bing Webmaster Tools</a> abre Configuración → Acceso de API → Clave de API. La clave puede dar acceso a otras propiedades de esa cuenta. Este panel solo consulta cicentro.com.co y guarda la clave cifrada.</p>'.$form.'<label>Clave de Bing<input type="password" name="bing_key" required autocomplete="off" maxlength="128"></label><button name="accion" value="bwt_connect">Validar y sincronizar</button></form>';
        if($row)echo $form.'<label><input type="checkbox" required> Retirar la clave local y los informes automáticos</label><button name="accion" value="bwt_forget">Desconectar Bing</button></form>';
        echo '</details>';
    }
    echo '</section>';
}
