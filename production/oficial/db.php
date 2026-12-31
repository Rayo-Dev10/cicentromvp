<?php
declare(strict_types=1);

// La raíz oficial incluye su propio motor. Usar un par de archivos completo y de la misma instalación.
$own=dirname(__DIR__);
$shared=dirname($own).'/cicentro-site';
define('CI_CONFIG_ROOT',is_file($own.'/config.php')||is_file($own.'/connection.txt')?$own:$shared);
if (!is_file(CI_CONFIG_ROOT.'/config.php') || !is_file(CI_CONFIG_ROOT.'/connection.txt')) {
    http_response_code(503);
    header('Retry-After: 300');
    exit('Servicio temporalmente no disponible.');
}
require __DIR__.'/connection.php';
unset($pass);
if (($cfg['app'] ?? null) !== 'site' ||
    !in_array($cfg['origin'] ?? null, ['https://portalci.rayogestion.com','https://cicentro.com.co'], true)) {
    throw new RuntimeException('La aplicación de origen no corresponde al sitio corporativo.');
}
$cfg['origin']='https://cicentro.com.co';
$cfg['indexed']=is_file(__DIR__.'/indexable') || is_file($own.'/indexable');
$cfg['local_pqr']=true;
$cfg['pqr']=$cfg['origin'].'/pqr';
$cfg['fallback_pqr']='https://pqr.rayogestion.com/';
