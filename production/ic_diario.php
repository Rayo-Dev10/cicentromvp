<?php
declare(strict_types=1);
if(PHP_SAPI!=='cli'){http_response_code(404);exit;}
ini_set('display_errors','0');
require __DIR__.'/db.php';
require __DIR__.'/cms.php';
require __DIR__.'/analitica.php';
require __DIR__.'/noticias.php';
require __DIR__.'/ic_fuentes.php';
try {
    ic_install();
    mapa_limpiar();
    an_cleanup();
    if (($argv[1]??'')==='estado') {
        $index=ic_index();
        echo 'Panel listo. Mapa agregado '.(mapa_activo()?'activo':'pausado').'. Analítica detallada '.(!empty(an_config()['enabled'])?'activa':'pausada').'. '
          .$index['total'].' páginas públicas. Credencial de Google '.(gsc_status()['configured']?'instalada':'pendiente').".\n";
        exit(0);
    }
    q('UPDATE ic_control SET last_job=NOW() WHERE id=1');
    if (!gsc_status()['configured']) exit(0);
    ic_sync(true);
} catch(Throwable $e) {
    error_log('CI inteligencia diaria: consulta pendiente en '.basename($e->getFile()).' línea '.$e->getLine());
    exit(1);
}
