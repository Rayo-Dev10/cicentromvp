<?php
declare(strict_types=1);

// Estado fuera de web/. Una sola instalación publica y conserva el inventario
// anterior hasta que IndexNow acepte el lote. No usa credenciales de Google.
const INDEXNOW_ORIGIN='https://cicentro.com.co';
const INDEXNOW_STATE=__DIR__.'/indexnow-state.json';
const INDEXNOW_KEY_FILE=__DIR__.'/indexnow-public.txt';

function indexnow_status(): array {
    $empty=['last_run'=>null,'sent'=>0,'status'=>'Pendiente del primer ciclo','http'=>null];
    if (!is_file(INDEXNOW_STATE)) return $empty;
    $data=json_decode((string)@file_get_contents(INDEXNOW_STATE),true);
    if (!is_array($data)) return ['status'=>'Revisar el estado local']+$empty;
    return array_intersect_key($data,$empty)+$empty;
}

function indexnow_write(string $file,string $content): void {
    $tmp=$file.'.'.bin2hex(random_bytes(8));
    try {
        if (file_put_contents($tmp,$content)!==strlen($content) || !rename($tmp,$file)) {
            throw new RuntimeException('No se pudo guardar el estado de IndexNow.');
        }
    } finally {if (is_file($tmp)) unlink($tmp);}
}

function indexnow_route(string $route): bool {
    return strlen($route)<=255 && preg_match('~^/(?:[a-z0-9-]+/)*$~D',$route)
        && !preg_match('~^/(?:admin|api|cron|pqr|pulso|preview|privado|ingresar)/~',$route);
}

function indexnow_snapshot(): array {
    $catalog=cms_catalog();
    if (($catalog['origin']??'')!==INDEXNOW_ORIGIN) throw new RuntimeException('Origen incorrecto.');
    $state=cms_get_public_state($catalog,'');
    $news=noticias_activas();
    $dates=function_exists('cms_public_dates')?cms_public_dates($catalog,$state,$news):[];
    $result=[];
    foreach ($catalog['pages'] as $route=>$meta) {
        if (!cms_indexable($route,$catalog,$state) || !indexnow_route($route)) continue;
        $source=__DIR__.'/pages'.$route.'index.html';
        $digest=hash_file('sha256',$source);
        if (!$digest) throw new RuntimeException('Falta una página publicada.');
        $data=[$digest,$dates[$route]??null,$state['pages'][$route]['fields']??[]];
        if ($route==='/' && $news) {
            $selected=array_intersect_key($news,array_flip(noticias_elegidas()));
            $data[]=[(bool)$selected,$selected?:array_slice($news,0,1,true)];
        }
        $result[$route]=hash('sha256',json_encode($data,JSON_THROW_ON_ERROR));
    }
    if (!isset($result['/'])) throw new RuntimeException('Mapa incompleto.');
    if ($news) {
        $result['/noticias/']=hash('sha256',json_encode($news,JSON_THROW_ON_ERROR));
        foreach ($news as $slug=>$item) {
            $route='/noticias/'.$slug.'/';
            if (indexnow_route($route)) $result[$route]=hash('sha256',json_encode([$item,$dates[$route]??null],JSON_THROW_ON_ERROR));
        }
    }
    return $result;
}

function indexnow_diff(array $before,array $after): array {
    $paths=[];
    foreach ($after+$before as $path=>$_) {
        if (is_string($path) && indexnow_route($path) && ($before[$path]??null)!==($after[$path]??null))
            $paths[]=$path;
        if (count($paths)===10000) break;
    }
    return $paths;
}

function indexnow_submit(array $paths,string $key): int {
    $json=json_encode(['host'=>'cicentro.com.co','key'=>$key,'keyLocation'=>INDEXNOW_ORIGIN.'/'.$key.'.txt',
        'urlList'=>array_map(static fn($p)=>INDEXNOW_ORIGIN.$p,$paths)],JSON_UNESCAPED_SLASHES|JSON_THROW_ON_ERROR);
    $ch=curl_init('https://api.indexnow.org/indexnow');
    curl_setopt_array($ch,[CURLOPT_POST=>true,CURLOPT_POSTFIELDS=>$json,CURLOPT_RETURNTRANSFER=>true,
        CURLOPT_HTTPHEADER=>['Content-Type: application/json; charset=utf-8'],CURLOPT_FOLLOWLOCATION=>false,
        CURLOPT_CONNECTTIMEOUT=>4,CURLOPT_TIMEOUT=>12,CURLOPT_SSL_VERIFYPEER=>true,CURLOPT_SSL_VERIFYHOST=>2]);
    return curl_exec($ch)===false?0:(int)curl_getinfo($ch,CURLINFO_RESPONSE_CODE);
}

function indexnow_advance(array $before,array $after,callable $send): array {
    $paths=indexnow_diff($before,$after);
    $http=$paths?$send($paths):null;
    $accepted=in_array($http,[200,202],true);
    if ($accepted) foreach ($paths as $path) {
        if (isset($after[$path])) $before[$path]=$after[$path];
        else unset($before[$path]);
    }
    $message=match($http){
        null=>'Sin cambios públicos',200=>'Avisos recibidos. La indexación depende del buscador.',
        202=>'Lote recibido, pendiente de validación.',429=>'Límite temporal. Se reintentará en el próximo ciclo.',
        default=>'Envío pendiente. Se reintentará en el próximo ciclo.'
    };
    return ['last_run'=>date('Y-m-d H:i:s'),'sent'=>$accepted?count($paths):0,
        'status'=>$message,'http'=>$http,'snapshot'=>$before];
}

function indexnow_run(): bool {
    global $cfg,$db;
    if (PHP_SAPI!=='cli' || !defined('CI_CONFIG_ROOT') || basename(dirname(__DIR__))!=='cicentro-oficial'
        || getenv('CI_QA_MYSQL_PORT') || getenv('TEST_DB') || !$db || empty($cfg['indexed'])
        || ($cfg['origin']??'')!==INDEXNOW_ORIGIN || ($cfg['app']??'')!=='site') return false;
    $lock=fopen(__DIR__.'/indexnow.lock','c');
    if (!$lock || !flock($lock,LOCK_EX|LOCK_NB)) return false;
    try {
        $saved=is_file(INDEXNOW_STATE)?json_decode(file_get_contents(INDEXNOW_STATE),true,16,JSON_THROW_ON_ERROR):[];
        if (!is_file(INDEXNOW_KEY_FILE)) indexnow_write(INDEXNOW_KEY_FILE,bin2hex(random_bytes(16)));
        $key=file_get_contents(INDEXNOW_KEY_FILE);
        if (!preg_match('/^[a-f0-9]{32}$/D',$key)) throw new RuntimeException('Clave local inválida.');
        $snapshot=indexnow_snapshot();
        $next=indexnow_advance($saved['snapshot']??[],$snapshot,static fn($paths)=>indexnow_submit($paths,$key));
        indexnow_write(INDEXNOW_STATE,json_encode($next,JSON_THROW_ON_ERROR));
        return in_array($next['http'],[null,200,202],true);
    } finally {fclose($lock);}
}
