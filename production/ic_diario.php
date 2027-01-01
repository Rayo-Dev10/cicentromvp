<?php
declare(strict_types=1);
if(PHP_SAPI!=='cli'){http_response_code(404);exit;}
ini_set('display_errors','0');
require __DIR__.'/db.php';
require __DIR__.'/cms.php';
require __DIR__.'/analitica.php';
require __DIR__.'/noticias.php';
require __DIR__.'/ic_fuentes.php';
require_once __DIR__.'/indexnow.php';
try {
    ic_install();
    mapa_limpiar();
    an_cleanup();
    if (($argv[1]??'')==='estado') {
        $index=ic_index();
        $state=gsc_oauth_status()['state'];
        $crypto=function_exists('curl_init') && hash_equals('oauth',gsc_oauth_unseal([
            'sealed'=>gsc_oauth_seal(['client_id'=>'oauth','client_secret'=>'check'],0,'ready'),
            'revision'=>0,'status'=>'ready'])['client_id']);
        echo 'Panel listo. Mapa agregado '.(mapa_activo()?'activo':'pausado').'. Analítica detallada '.(!empty(an_config()['enabled'])?'activa':'pausada').'. '
          .$index['total'].' páginas públicas. Credencial de Google '.($state==='connected'?'instalada':'pendiente').". OAuth web: ".$state.
          '. Protección local y cURL: '.($crypto?'disponibles':'revisar').".\n";
        exit(0);
    }
    $indexOnly=($argv[1]??'')==='indexnow';
    try {
        $delivered=indexnow_run();
        if ($indexOnly) {
            echo $delivered?indexnow_status()['status']."\n":"IndexNow pendiente.\n";
            exit($delivered?0:1);
        }
    } catch (Throwable $e) {
        error_log('CI IndexNow: revisar el ciclo de avisos.');
        if ($indexOnly) exit(1);
    }
    try {require_once __DIR__."/bing.php";bwt_sync();}
    catch(Throwable $e){error_log("CI Bing: revisar la conexión en Visibilidad.");}
    q('UPDATE ic_control SET last_job=NOW() WHERE id=1');
    if (!gsc_status()['configured']) exit(0);
    ic_sync(true);
} catch(Throwable $e) {
    error_log('CI inteligencia diaria: consulta pendiente en '.basename($e->getFile()).' línea '.$e->getLine());
    exit(1);
}
