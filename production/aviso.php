<?php
declare(strict_types=1);
// Cron privado cada cinco minutos. El correo solo identifica la referencia.
if (PHP_SAPI!=='cli') { http_response_code(404); exit; }
require __DIR__.'/db.php';
require_once __DIR__.'/notificar.php';
try {
    [$sent,$failed]=leads_notify();
} catch (Throwable $e) {
    fwrite(STDERR,"No se pudo procesar la cola comercial. Revisa configuración y conexión.\n");
    exit(1);
}
echo "Aceptados: $sent. Pendientes de reintento: $failed.\n";
exit($failed?1:0);
