<?php
declare(strict_types=1);

/**
 * Search Analytics, tipo web. Los días del informe son del Pacífico, las horas
 * de sincronización de Bogotá. Cada ventana se guarda completa y nunca se suma
 * a otra. Consultas y páginas son desgloses distintos, con omisiones de Google.
 * Los totales salen exclusivamente de la serie diaria agrupada por propiedad.
 * El controlador autentica y comprueba CSRF o la firma de la integración antes
 * de invocar las operaciones. Este módulo no registra rutas HTTP.
 */
const GSC_SITE='https://cicentro.com.co/';
const GSC_SCOPE='https://www.googleapis.com/auth/webmasters.readonly';
const GSC_OAUTH='https://oauth2.googleapis.com/token';
const GSC_LIMIT=1000;
const GSC_FIELDS=['days'=>['date'],'queries'=>['query'],'pages'=>['page'],'pairs'=>['query','page']];
const GSC_KEY=__DIR__.'/../search-console.json';

function gsc_check(bool $ok,string $message='Revisa el formato del informe de Search Console.'): void {
    if (!$ok) throw new DomainException($message);
}
function gsc_authorize(): void {
    global $cfg;
    gsc_check(($cfg['app']??'')==='site' && ($cfg['origin']??'').'/'===GSC_SITE,
        'La conexión de Google solo está disponible en el sitio oficial.');
}
function gsc_date(string $day): DateTimeImmutable {
    gsc_check((bool)preg_match('/^[1-9]\d{3}-\d{2}-\d{2}$/D',$day),'Usa fechas válidas en formato AAAA-MM-DD.');
    $date=DateTimeImmutable::createFromFormat('!Y-m-d',$day,new DateTimeZone('America/Los_Angeles'));
    gsc_check($date && $date->format('Y-m-d')===$day,'Usa fechas válidas en formato AAAA-MM-DD.');
    return $date;
}
function gsc_range(string $start,string $end): void {
    $from=gsc_date($start); $to=gsc_date($end);
    // El filtro común del panel incluye hoy en Bogotá, incluso antes de medianoche en California.
    $today=(new DateTimeImmutable('today',new DateTimeZone('America/Bogota')))->format('Y-m-d');
    gsc_check($from<=$to && $to<=$from->modify('+92 days') && $end<=$today,
        'Selecciona un intervalo de hasta 93 días, sin fechas futuras.');
}
function gsc_schema(): void {
    q("CREATE TABLE IF NOT EXISTS gsc_sync_state (
        id TINYINT UNSIGNED PRIMARY KEY, source VARCHAR(16), state VARCHAR(12) NOT NULL,
        synced_at DATETIME, attempted_at DATETIME, error VARCHAR(255)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");
    q("CREATE TABLE IF NOT EXISTS gsc_reports (
        from_day DATE NOT NULL, to_day DATE NOT NULL, source VARCHAR(16) NOT NULL,
        updated_at DATETIME NOT NULL, payload MEDIUMTEXT NOT NULL,
        PRIMARY KEY(from_day,to_day), KEY recent(to_day,from_day), KEY cleanup(updated_at)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");
    q("INSERT IGNORE INTO gsc_sync_state(id,state) VALUES(1,'pending')");
}
function gsc_status(): array {
    $state=['configured'=>is_file(GSC_KEY)&&!is_link(GSC_KEY)&&is_readable(GSC_KEY),
        'state'=>'pending','source'=>null,'synced_at'=>null,'attempted_at'=>null,'error'=>null,'periods'=>[]];
    try {
        $row=q('SELECT state,source,synced_at,attempted_at,error FROM gsc_sync_state WHERE id=1')->fetch();
        if ($row) $state=array_replace($state,$row);
        $state['periods']=q('SELECT from_day AS `start`,to_day AS `end`,source,updated_at FROM gsc_reports
            WHERE updated_at >= NOW() - INTERVAL 120 DAY ORDER BY to_day DESC,from_day DESC LIMIT 120')->fetchAll();
    } catch(PDOException $e) {
        if ($e->getCode()!=='42S02') throw $e;
    }
    return $state;
}
function gsc_report(string $start='',string $end=''): array {
    $empty=['start'=>null,'end'=>null,'source'=>null,'updated_at'=>null,'totals'=>null,'queries'=>[],
        'pages'=>[],'pairs'=>[],'days'=>[],'limited'=>false,'parts'=>[]];
    $filter=$start!=='' || $end!=='';
    if ($filter) gsc_range($start,$end);
    try {
        $r=q('SELECT * FROM gsc_reports WHERE updated_at >= NOW() - INTERVAL 120 DAY '.
            ($filter?'AND from_day=? AND to_day=? ':'').'ORDER BY to_day DESC,from_day DESC LIMIT 1',
            $filter?[$start,$end]:[])->fetch();
    } catch(PDOException $e) {
        if ($e->getCode()==='42S02') return $empty;
        throw $e;
    }
    if (!$r) return $empty;
    $parts=json_decode($r['payload'],true,32,JSON_THROW_ON_ERROR);
    $result=array_replace($empty,['start'=>$r['from_day'],'end'=>$r['to_day'],'source'=>$r['source'],
        'updated_at'=>$r['updated_at'],'parts'=>array_keys($parts)]);
    foreach ($parts as $kind=>$part) {
        $result[$kind]=$part['rows'];
        $result['limited']=$result['limited'] || $part['limited'];
    }
    if ($result['days']) {
        $clicks=$impressions=$sum=0;
        foreach ($result['days'] as $r) {
            $clicks+=$r['clicks'];
            $impressions+=$r['impressions'];
            $sum+=$r['impressions']*$r['position'];
        }
        $result['totals']=['clicks'=>$clicks,'impressions'=>$impressions,'ctr'=>$impressions?$clicks/$impressions:0,
            'position'=>$impressions?$sum/$impressions:null];
    }
    return $result;
}

// No conservar parámetros, identificadores de solicitudes, contactos o acceso privado.
function gsc_page(string $url): ?string {
    if (!str_starts_with($url,GSC_SITE)) return null;
    $path=substr($url,strlen(GSC_SITE)-1);
    if (!preg_match('~^/(?:[a-z0-9-]+/)*$~D',$path) || strlen($path)>255 ||
        preg_match('~^/(?:api|admin|pqr|pqrs|cuenta|ingresar|registro|activar|salir|inicializar|verificar|pulso|ci-pulso|costeador|cron)(?:/|$)~',$path)) return null;
    return $path;
}
function gsc_query(string $term): ?string {
    if (!mb_check_encoding($term,'UTF-8') || strlen($term)>800) return null;
    $term=trim(preg_replace('/\s+/u',' ',$term));
    if ($term==='' || mb_strlen($term)>200 ||
        preg_match('~^[-+=@]|[<@>]|[\p{Cc}\p{Cf}]|https?://|(?:\d[ ().+-]*){7}|\bci-[a-f0-9]{12,}\b~iu',$term)) return null;
    return $term;
}
function gsc_metric(mixed $value,bool $integer=true): int|float {
    gsc_check((is_int($value)||is_float($value)) && is_finite($value) && $value>=0 && $value<=1000000000000);
    if (!$integer) return (float)$value;
    gsc_check((int)$value==$value);
    return (int)$value;
}
function gsc_part(string $kind,array $raw,string $from,string $to): array {
    $fields=GSC_FIELDS[$kind];
    gsc_check(array_is_list($raw) && count($raw)<=GSC_LIMIT,'Usa hasta 1.000 filas por dimensión.');
    $limited=count($raw)===GSC_LIMIT;
    $rows=[]; $seen=[];
    foreach ($raw as $line) {
        $keys=$line['keys']??null;
        gsc_check(is_array($keys) && array_is_list($keys) && count($keys)===count($fields));
        $row=['day'=>null,'page'=>null,'query'=>null];
        foreach ($fields as $i=>$key) {
            gsc_check(is_string($keys[$i]));
            $value=$keys[$i];
            if ($key==='date') {
                gsc_date($value);
                gsc_check($value>=$from && $value<=$to,'Las fechas del archivo no coinciden con el periodo elegido.');
                $row['day']=$value;
            } else {
                $row[$key]=$key==='query'?gsc_query($value):gsc_page($value);
                if ($row[$key]===null) { $limited=true;continue 2; }
            }
        }
        $id=implode("\n",$row);
        gsc_check(!isset($seen[$id]),'Hay filas repetidas. Exporta una sola dimensión y periodo.');
        $seen[$id]=true;
        $clicks=gsc_metric($line['clicks']??null);
        $impressions=gsc_metric($line['impressions']??null);
        $position=gsc_metric($line['position']??null,false);
        gsc_check($impressions>0 ? $position>0 : $clicks===0);
        $rows[]=$row+['clicks'=>$clicks,'impressions'=>$impressions,'position'=>$position,
            'ctr'=>$impressions?$clicks/$impressions:0];
    }
    if ($kind==='days') usort($rows,static fn($a,$b)=>strcmp($a['day'],$b['day']));
    else usort($rows,static fn($a,$b)=>($b['clicks']<=>$a['clicks'])?:($b['impressions']<=>$a['impressions']));
    return ['rows'=>$rows,'limited'=>$limited];
}

/** Las fechas y las cuatro dimensiones de un envío se publican en una sola transacción. */
function gsc_save(array $periods,string $source): array {
    global $db;
    gsc_authorize();
    gsc_check(array_is_list($periods) && count($periods)<=4 && in_array($source,['api','apps_script','csv'],true));
    $keys=[];
    foreach ($periods as $period) {
        $start=$period['start']??null; $end=$period['end']??null;
        gsc_check(is_string($start) && is_string($end) && !isset($keys[$start.$end]));
        gsc_range($start,$end);
        $keys[$start.$end]=true;
    }
    gsc_schema();
    $db->beginTransaction();
    try {
        q('SELECT id FROM gsc_sync_state WHERE id=1 FOR UPDATE')->fetch();
        $hasData=false;
        foreach ($periods as $period) {
            $start=$period['start'];$end=$period['end'];
            $parts=[];
            foreach (GSC_FIELDS as $kind=>$_) {
                if ($source==='csv' && !isset($period[$kind])) continue;
                gsc_check(is_array($period[$kind]??null));
                $part=gsc_part($kind,$period[$kind],$start,$end);
                if ($source==='csv') gsc_check((bool)$part['rows'],'El CSV no contiene filas válidas para el sitio.');
                $parts[$kind]=$part;
            }
            if ($source==='csv') {
                gsc_check(count($parts)===1);
                $old=q('SELECT source,payload FROM gsc_reports WHERE from_day=? AND to_day=?',[$start,$end])->fetch();
                if ($old) {
                    gsc_check($old['source']==='csv','Este periodo ya se recibió directamente de Google.');
                    $parts+=json_decode($old['payload'],true,32,JSON_THROW_ON_ERROR);
                }
            }
            if (array_filter(array_column($parts,'rows'))) $hasData=true;
            $data=json_encode($parts,JSON_UNESCAPED_SLASHES|JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR);
            q('INSERT INTO gsc_reports(from_day,to_day,source,updated_at,payload) VALUES(?,?,?,NOW(),?)
                ON DUPLICATE KEY UPDATE source=?,updated_at=NOW(),payload=?',[$start,$end,$source,$data,$source,$data]);
        }
        q('DELETE FROM gsc_reports WHERE updated_at < NOW() - INTERVAL 120 DAY');
        q('UPDATE gsc_sync_state SET source=?,state=?,attempted_at=NOW(),synced_at=NOW(),error=NULL WHERE id=1',
            [$source,$hasData?'ready':'empty']);
        $db->commit();
    } catch(Throwable $e) {
        if ($db->inTransaction()) $db->rollBack();
        throw $e;
    }
    return gsc_status();
}

/** Integración interna. Recibe las filas originales de Search Analytics, tras validar su origen. */
function gsc_ingest(array $periods): array {
    return gsc_save($periods,'apps_script');
}

/** Importa solo una pestaña por vez del CSV ya descomprimido de Rendimiento web. */
function gsc_csv_count(string $value): int {
    $value=trim($value);
    gsc_check((bool)preg_match('/^(?:[0-9]{1,13}|[0-9]{1,3}([,. ])[0-9]{3}(?:\1[0-9]{3})*)$/D',$value),
        'Las columnas de clics e impresiones deben contener enteros.');
    return (int)str_replace(['.',',',' '],'',$value);
}
function gsc_csv(string $data,string $start,string $end): array {
    gsc_range($start,$end);
    gsc_check(strlen($data)<=2097152 && mb_check_encoding($data,'UTF-8') && !str_contains($data,"\0"),
        'Selecciona un CSV en UTF-8 de hasta 2 MB.');
    $data=preg_replace('/^\xEF\xBB\xBF/','',$data);
    $sep=null;
    $first=explode("\n",$data,2)[0];
    foreach ([',',';', "\t"] as $char) {
        if (count(str_getcsv($first,$char,'"',''))===5) { $sep=$char;break; }
    }
    gsc_check($sep!==null,'Exporta sin comparación la tabla Consultas, Páginas o Fechas de Rendimiento.');
    $f=fopen('php://memory','w+b');
    try {
        fwrite($f,$data);rewind($f);
        $header=array_map(static fn($s)=>strtr(mb_strtolower(trim((string)$s)),['á'=>'a','é'=>'e','í'=>'i','ó'=>'o','ú'=>'u']),
            fgetcsv($f,0,$sep,'"',''));
        $kind=match ($header[0]) {
            'consultas principales','consultas','consulta','top queries','query','queries','consultas mas frecuentes'=>'queries',
            'paginas principales','paginas','pagina','top pages','page','pages'=>'pages',
            'fecha','fechas','date','dates'=>'days',
            default=>null
        };
        gsc_check($kind && in_array($header[1],['clics','clicks'],true)
            && in_array($header[2],['impresiones','impressions'],true) && $header[3]==='ctr'
            && in_array($header[4],['posicion','position','posicion media','average position'],true),
            'Usa el CSV original de Consultas, Páginas o Fechas con las cuatro métricas.');
        $rows=[];
        while (($line=fgetcsv($f,0,$sep,'"',''))!==false) {
            if ($line===[null]) continue;
            gsc_check(count($line)===5 && count($rows)<GSC_LIMIT,'Comprueba las cinco columnas y el máximo de 1.000 filas.');
            [$key,$c,$i,$ctr,$pos]=array_map('trim',$line);
            $clicks=gsc_csv_count($c); $impressions=gsc_csv_count($i);
            if (!$impressions && in_array($pos,['','-','—'],true)) $pos='0';
            gsc_check((bool)preg_match('/^[0-9]{1,9}(?:[.,][0-9]+)?$/D',$pos),'Revisa la columna de posición.');
            if ($kind==='pages') gsc_check(str_starts_with($key,GSC_SITE),'Usa el prefijo https://cicentro.com.co/.');
            if ($kind==='days' && preg_match('~^(\d{1,2})/(\d{1,2})/(\d{4})$~D',$key,$m)) {
                [$month,$day]=$header[1]==='clics'?[$m[2],$m[1]]:[$m[1],$m[2]];
                $key=sprintf('%04d-%02d-%02d',$m[3],$month,$day);
            }
            // El CTR exportado puede venir redondeado o localizado. Nunca se ejecutan celdas.
            $rows[]=['keys'=>[$key],'clicks'=>$clicks,'impressions'=>$impressions,'position'=>(float)str_replace(',','.',$pos)];
        }
        gsc_check((bool)$rows,'El archivo está vacío.');
        return ['start'=>$start,'end'=>$end,$kind=>$rows];
    } finally { fclose($f); }
}
function gsc_upload(array $file,string $start,string $end): array {
    gsc_authorize();
    gsc_check(($file['error']??-1)===UPLOAD_ERR_OK && is_string($file['tmp_name']??null)
        && is_uploaded_file($file['tmp_name']) && is_string($file['name']??null)
        && str_ends_with(strtolower($file['name']),'.csv'),'Adjunta el CSV de Search Console sin comprimir.');
    $bytes=file_get_contents($file['tmp_name'],false,null,0,2097153);
    gsc_check(is_string($bytes),'No se pudo leer el CSV.');
    return gsc_save([gsc_csv($bytes,$start,$end)],'csv');
}

function gsc_b64(string $value): string {
    return rtrim(strtr(base64_encode($value),'+/','-_'),'=');
}

/** Destinos cerrados. No seguir redirecciones ni confiar en URL aportadas por el archivo. */
function gsc_http(string $resource,#[SensitiveParameter] string $token,#[SensitiveParameter] ?string $data): array {
    gsc_check(function_exists('curl_init'),'El servidor necesita cURL para conectarse a Google.');
    $root='https://www.googleapis.com/webmasters/v3/sites/'.rawurlencode(GSC_SITE);
    $url=match ($resource) {
        'oauth'=>GSC_OAUTH,
        'query'=>$root.'/searchAnalytics/query',
        'sitemap'=>$root.'/sitemaps/'.rawurlencode(GSC_SITE.'sitemap.xml'),
        'inspect'=>'https://searchconsole.googleapis.com/v1/urlInspection/index:inspect',
        default=>throw new DomainException('Operación de Google desconocida.')
    };
    $headers=['Accept: application/json'];
    if ($resource!=='oauth') {
        gsc_check((bool)preg_match('#^[a-zA-Z0-9._+~/=-]{10,8192}$#D',$token),'La autorización de Google no es válida.');
        $headers[]='Authorization: Bearer '.$token;
    }
    if ($data!==null) $headers[]='Content-Type: '.($resource==='oauth'?'application/x-www-form-urlencoded':'application/json');
    $curl=curl_init($url);
    $raw='';
    curl_setopt_array($curl,[
        CURLOPT_HTTPHEADER=>$headers,CURLOPT_FOLLOWLOCATION=>false,CURLOPT_PROTOCOLS=>CURLPROTO_HTTPS,
        CURLOPT_SSL_VERIFYHOST=>2,CURLOPT_SSL_VERIFYPEER=>true,CURLOPT_CONNECTTIMEOUT=>5,CURLOPT_TIMEOUT=>12,
        CURLOPT_WRITEFUNCTION=>static function($handle,string $chunk) use (&$raw): int {
            if (strlen($raw)+strlen($chunk)>4194304) return 0;
            $raw.=$chunk;
            return strlen($chunk);
        }
    ]);
    if ($data!==null) curl_setopt($curl,CURLOPT_POSTFIELDS,$data);
    $ok=curl_exec($curl);
    $code=(int)curl_getinfo($curl,CURLINFO_RESPONSE_CODE);
    gsc_check($ok!==false,'No se completó la conexión segura a Google. Conservamos el informe anterior.');
    if ($code!==200) throw new DomainException(match ($code) {
        401=>'Google no aceptó la autorización. Revisa su vigencia.',
        403=>'Comprueba que la API esté habilitada y que la cuenta pueda leer la propiedad en Search Console.',
        429=>'Google ha limitado las consultas. Inténtalo más tarde.',
        default=>$resource==='oauth'?'Google no pudo validar la cuenta de servicio.':'No se pudo consultar Search Console (HTTP '.$code.').'
    });
    $json=json_decode($raw,true,48);
    gsc_check(is_array($json) && !isset($json['error']),'Google no devolvió un informe válido.');
    return $json;
}
function gsc_token(): string {
    gsc_authorize();
    gsc_check(!is_link(GSC_KEY) && is_file(GSC_KEY) && is_readable(GSC_KEY),'Falta configurar la cuenta de servicio privada de Search Console.');
    gsc_check(function_exists('openssl_sign'),'El servidor necesita OpenSSL para la conexión a Google.');
    $raw=@file_get_contents(GSC_KEY,false,null,0,32769);
    $account=json_decode((string)$raw,true,8);
    gsc_check(is_string($raw) && strlen($raw)<=32768 && ($account['type']??'')==='service_account'
        && is_string($account['client_email']??null) && is_string($account['private_key']??null)
        && preg_match('/^[a-z0-9._-]+@[a-z0-9.-]+\.gserviceaccount\.com$/D',$account['client_email'])
        && str_starts_with($account['private_key'],'-----BEGIN PRIVATE KEY-----'),
        'El archivo de cuenta de servicio no es válido.');
    $now=time();
    $claim=['iss'=>$account['client_email'],'scope'=>GSC_SCOPE,'aud'=>GSC_OAUTH,'iat'=>$now,'exp'=>$now+600];
    $body=gsc_b64('{"alg":"RS256","typ":"JWT"}').'.'.gsc_b64(json_encode($claim,JSON_THROW_ON_ERROR));
    $key=@openssl_pkey_get_private($account['private_key']);
    gsc_check($key && @openssl_sign($body,$sig,$key,OPENSSL_ALGO_SHA256),'No se pudo validar la clave privada de la cuenta de servicio.');
    $auth=gsc_http('oauth','',http_build_query(['grant_type'=>'urn:ietf:params:oauth:grant-type:jwt-bearer',
        'assertion'=>$body.'.'.gsc_b64($sig)]));
    gsc_check(is_string($auth['access_token']??null) && $auth['access_token']!=='','No se recibió autorización de Google.');
    return $auth['access_token'];
}
function gsc_request(#[SensitiveParameter] string $token,string $resource,array $body=[]): array {
    gsc_authorize();
    if ($resource==='sitemap') return gsc_http('sitemap',$token,null);
    if ($resource==='inspect') {
        $url=$body['inspectionUrl']??null;
        gsc_check(is_string($url) && gsc_page($url)!==null,'La URL no está en las páginas públicas del sitio oficial.');
        $body=['inspectionUrl'=>$url,'siteUrl'=>GSC_SITE,'languageCode'=>'es-CO'];
    } else {
        gsc_check($resource==='query','Operación de Google desconocida.');
        $body['dataState']='final';$body['type']='web';
    }
    return gsc_http($resource,$token,json_encode($body,JSON_THROW_ON_ERROR));
}

/**
 * La serie sin filtros determina la última fecha consolidada. Google puede
 * omitir días sin datos, por eso no se inventan fechas ni métricas en cero.
 */
function gsc_fetch_periods(callable $read,DateTimeImmutable $today): array {
    $today=$today->setTimezone(new DateTimeZone('America/Los_Angeles'))->setTime(0,0);
    $start=$today->modify('-90 days')->format('Y-m-d');
    $end=$today->modify('-1 day')->format('Y-m-d');
    $raw=$read(['startDate'=>$start,'endDate'=>$end,'dimensions'=>['date'],'rowLimit'=>100,'aggregationType'=>'byProperty']);
    $dates=gsc_part('days',$raw,$start,$end)['rows'];
    if (!$dates) return [];
    $last=gsc_date($dates[array_key_last($dates)]['day']);
    $periods=[];
    foreach ([7,28] as $n) {
        foreach ([0,$n] as $offset) {
            $to=$last->modify('-'.$offset.' days');
            $end=$to->format('Y-m-d');
            $start=$to->modify('-'.($n-1).' days')->format('Y-m-d');
            $days=array_values(array_filter($raw,static fn($row)=>$row['keys'][0]>=$start && $row['keys'][0]<=$end));
            $period=['start'=>$start,'end'=>$end,'days'=>$days];
            foreach (GSC_FIELDS as $kind=>$dims) {
                if ($kind==='days') continue;
                $period[$kind]=$days?$read(['startDate'=>$start,'endDate'=>$end,'dimensions'=>$dims,
                    'rowLimit'=>GSC_LIMIT,'aggregationType'=>in_array('page',$dims,true)?'byPage':'byProperty']):[];
            }
            $periods[]=$period;
        }
    }
    return $periods;
}
function gsc_sync(#[SensitiveParameter] ?string $token=null): array {
    gsc_authorize();
    gsc_schema();
    try {
        $token??=gsc_token();
        $periods=gsc_fetch_periods(static function(array $args) use ($token): array {
            $response=gsc_request($token,'query',$args);
            gsc_check(isset($response['responseAggregationType']) && is_array($response['rows']??[]),
                'La respuesta de Google está incompleta. Se mantiene el informe anterior.');
            return $response['rows']??[];
        },new DateTimeImmutable('now'));
        return gsc_save($periods,'api');
    } catch(Throwable $e) {
        $message=$e instanceof DomainException?$e->getMessage():'No se actualizó Search Console. Se mantiene el último informe.';
        q("UPDATE gsc_sync_state SET state='error',attempted_at=NOW(),error=? WHERE id=1",[$message]);
        throw new DomainException($message);
    }
}

if (PHP_SAPI==='cli' && realpath($_SERVER['SCRIPT_FILENAME']??'')===__FILE__) {
    if (($argv[1]??null)!=='sync') exit(2);
    ini_set('display_errors','0');
    ini_set('zend.exception_ignore_args','1');
    try {
        require __DIR__.'/db.php';
        $status=gsc_sync();
        echo $status['state']==='empty'?"Google no tiene datos consolidados.\n":"Search Console actualizado.\n";
    } catch(Throwable $e) {
        fwrite(STDERR,($e instanceof DomainException?$e->getMessage():'Falló la sincronización de Search Console.')."\n");
        exit(1);
    }
}
