<?php
declare(strict_types=1);

// El CMS de ambos dominios comparte la misma base y un único proceso de avisos.
// Las credenciales sólo existen en el directorio privado del sitio original.
require dirname(__DIR__, 2).'/cicentro-site/app/db.php';
unset($pass);
if (($cfg['app'] ?? null) !== 'site' ||
    !in_array($cfg['origin'] ?? null, ['https://portalci.rayogestion.com','https://cicentro.com.co'], true)) {
    throw new RuntimeException('La aplicación de origen no corresponde al sitio corporativo.');
}
$cfg['origin']='https://cicentro.com.co';
$cfg['indexed']=is_file(__DIR__.'/indexable');
$cfg['local_pqr']=true;
$cfg['pqr']=$cfg['origin'].'/pqr';
$cfg['fallback_pqr']='https://pqr.rayogestion.com/';
