<?php
declare(strict_types=1);
require_once __DIR__.'/search_console.php';
require_once __DIR__.'/mapa.php';
require_once __DIR__.'/inteligencia_metricas.php';

const IC_HOME='/admin/inteligencia';
const IC_GOOGLE='https://search.google.com/search-console/';
const IC_SCHEMA=3;
function ic_ready(): bool {
    try {return (int)q('SELECT version_no FROM ic_control WHERE id=1')->fetchColumn()>=IC_SCHEMA;}
    catch(PDOException $e){if ($e->getCode()==='42S02') return false;throw $e;}
}
function ic_install(): void {
    global $db;
    gsc_authorize();
    if(ic_ready()) return;
    // Una instalación v2 ya tiene métricas y mapa. La migración solo añade OAuth.
    try {
        if((int)q('SELECT version_no FROM ic_control WHERE id=1')->fetchColumn()===2){
            gsc_oauth_schema();
            q('UPDATE ic_control SET version_no=? WHERE id=1 AND version_no=2',[IC_SCHEMA]);
            return;
        }
    } catch(PDOException $e){if ($e->getCode()!=='42S02') throw $e;}
    foreach (['lead_attribution','analitica'] as $file) {
        $sql=file_get_contents(__DIR__.'/'.$file.'.sql');
        if (!$sql) throw new RuntimeException('Falta una migración.');
        foreach(explode(';',$sql) as $part) if(trim($part)!=='') $db->exec($part);
    }
    gsc_schema();
    mapa_instalar();
    ic_valor_instalar($db);
    q("CREATE TABLE IF NOT EXISTS ic_review (
        review_id CHAR(32) CHARACTER SET ascii PRIMARY KEY, title VARCHAR(190) NOT NULL,
        evidence VARCHAR(460) NOT NULL, recommendation VARCHAR(580) NOT NULL,
        target_route VARCHAR(255) NOT NULL, kpi VARCHAR(140) NOT NULL, owner_role VARCHAR(60) NOT NULL,
        state VARCHAR(16) NOT NULL, rev INT UNSIGNED NOT NULL, changed_at DATETIME NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");
    q("CREATE TABLE IF NOT EXISTS ic_inspection (
        route VARCHAR(255) CHARACTER SET ascii PRIMARY KEY, verdict VARCHAR(24) NOT NULL,
        coverage VARCHAR(240) NOT NULL, checked_at DATETIME NOT NULL, crawled_at DATETIME
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");
    q("CREATE TABLE IF NOT EXISTS ic_control (
        id TINYINT UNSIGNED PRIMARY KEY, version_no INT NOT NULL, last_job DATETIME, last_map DATETIME,
        reported BIGINT UNSIGNED, last_message VARCHAR(220)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");
    q('INSERT INTO ic_control (id,version_no) VALUES (1,?) ON DUPLICATE KEY UPDATE version_no=?',[IC_SCHEMA,IC_SCHEMA]);
}
function ic_paths(): array {
    global $cfg;
    if(empty($cfg['indexed'])) return [];
    $catalog=cms_catalog();
    $state=cms_get_public_state($catalog,'');
    $paths=[];
    foreach ($catalog['pages'] as $route=>$meta) if(cms_indexable($route,$catalog,$state)) $paths[]=$route;
    $news=noticias_activas();
    if($news){
        $paths[]='/noticias/';
        foreach ($news as $slug=>$row) $paths[]='/noticias/'.$slug.'/';
    }
    return $paths;
}
function ic_index(): array {
    $paths=ic_paths();
    $reports=q('SELECT * FROM ic_inspection WHERE checked_at >= NOW() - INTERVAL 14 DAY')->fetchAll();
    $byPath=array_column($reports,null,'route');
    $data=['total'=>count($paths),'indexed'=>0,'excluded'=>0,'unknown'=>0,'rows'=>[]];
    foreach ($paths as $path) {
        $r=$byPath[$path]??[];
        $s=match($r['verdict']??''){'PASS'=>'indexed','FAIL','NEUTRAL'=>'excluded',default=>'unknown'};
        $data[$s]++;
        $data['rows'][]=['path'=>$path,'state'=>$s]+$r;
    }
    return $data;
}
function ic_inspect(string $token,int $max=45): void {
    $map=gsc_request($token,'sitemap');
    $amount=null;
    foreach ($map['contents']??[] as $c) if (($c['type']??'')==='web' && isset($c['submitted']) && ctype_digit((string)$c['submitted'])) $amount=(int)$c['submitted'];
    $last=isset($map['lastDownloaded'])?strtotime((string)$map['lastDownloaded']):false;
    q('UPDATE ic_control SET last_map=?,reported=? WHERE id=1',[$last?gmdate('Y-m-d H:i:s',$last-18000):null,$amount]);
    $paths=ic_paths();
    $old=array_column(q('SELECT route,checked_at FROM ic_inspection')->fetchAll(),'checked_at','route');
    usort($paths,static fn($a,$b)=>strcmp($old[$a]??'',$old[$b]??''));
    $start=time();
    foreach (array_slice($paths,0,$max) as $path) {
        if(time()-$start>170) break;
        if(!preg_match('~^/(?:[a-z0-9-]+/)*$~D',$path) || strlen($path)>255) continue;
        $result=gsc_request($token,'inspect',['inspectionUrl'=>rtrim(GSC_SITE,'/').$path]);
        $r=$result['inspectionResult']['indexStatusResult']??null;
        if(!is_array($r)) continue;
        $crawl=strtotime((string)($r['lastCrawlTime']??''));
        $values=[mb_substr((string)($r['verdict']??''),0,24),mb_substr((string)($r['coverageState']??''),0,240),$crawl?gmdate('Y-m-d H:i:s',$crawl-18000):null];
        q('INSERT INTO ic_inspection(route,verdict,coverage,crawled_at,checked_at) VALUES(?,?,?,?,NOW())
          ON DUPLICATE KEY UPDATE verdict=?,coverage=?,crawled_at=?,checked_at=NOW()',[$path,...$values,...$values]);
    }
    q('DELETE FROM ic_inspection WHERE checked_at < NOW() - INTERVAL 30 DAY');
}
function ic_behavior(array $dates): array {
    $control=an_config();
    if(!$control) return ['enabled'=>false,'rows'=>[]];
    // La fila _ cuenta vistas. Las zonas contienen acciones. Nunca sumar las vistas por zona.
    $rows=[];
    // Solo cortes semanales cerrados con umbrales aplicados antes de combinar semanas.
    $weeks=[];
    for($i=1;$i<=53;$i++){
        $week=an_week($i);
        if ($week[0]<$dates[0]) break;
        if ($week[1]<=$dates[1]) $weeks[]=$week;
    }
    foreach($weeks as $week) foreach (an_rows($week) as $key=>$group) {
        [$route]=explode('|',$key);
        if (!an_route($route)) continue;
        $summary=$group['_'];unset($group['_']);
        $rows[$route]??=['route'=>$route,'views'=>0,'seconds'=>0,'scrolled'=>0,'actions'=>0,'repeats'=>0];
        $rows[$route]['views']+=$summary['views'];
        $rows[$route]['seconds']+=$summary['active_seconds'];
        $rows[$route]['scrolled']+=$summary['s75'];
        foreach($group as $zone){
            $rows[$route]['actions']+=$zone['actions'];
            $rows[$route]['repeats']+=$zone['repeat_groups'];
        }
    }
    usort($rows,static fn($a,$b)=>$b['views']<=>$a['views']);
    return ['enabled'=>(bool)$control['enabled'],'rows'=>$rows];
}
function ic_sync(bool $batch=false): string {
    gsc_authorize();
    gsc_lock();
    try {
        $token=gsc_token();
        $result=gsc_sync($token);
        $msg=$result['state']==='empty'?'Google aún no tiene datos de rendimiento consolidados.':
            'Se consultó el rendimiento de la propiedad.';
        try {
            ic_inspect($token,$batch?45:2);
            $msg.=' Se actualizó la lectura del mapa.';
        } catch(Throwable $e) {
            $msg.=' La inspección quedó pendiente. Revisa los permisos de lectura del mapa y las URL.';
        }
        q('UPDATE ic_control SET last_message=? WHERE id=1',[$msg]);
        return $msg;
    } catch (Throwable $e) {
        $reason=match(gsc_oauth_status()['state']){
            'revoked'=>'La autorización de Google venció o fue revocada. Conecta Google de nuevo.',
            'unreadable'=>'Revisa la protección de las credenciales en el servidor.',
            'connected'=>'No se pudo actualizar Search Console. Verifica el permiso de lectura y la API del proyecto.',
            default=>'Conecta Google desde Visibilidad.'
        };
        q('UPDATE ic_control SET last_message=? WHERE id=1',[$reason]);
        throw new DomainException($reason);
    } finally {
        gsc_unlock();
    }
}
