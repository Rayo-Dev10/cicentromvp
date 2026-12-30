<?php
declare(strict_types=1);
// Cron privado cada cinco minutos. El correo solo identifica la referencia.
if (PHP_SAPI!=='cli') { http_response_code(404); exit; }
require __DIR__.'/db.php';
$destinations=$cfg['notify']??[];
if (!$destinations) { echo "Avisos sin configurar.\n";exit; }
foreach($destinations as $to) {
    if (!is_string($to) || !filter_var($to,FILTER_VALIDATE_EMAIL) || preg_match('/[\r\n,]/',$to)) {
        fwrite(STDERR,"Revise los buzones internos de notificación.\n");exit(1);
    }
}
$to=implode(',',array_unique($destinations));
$rows=q('SELECT reference,attempts FROM leads WHERE next_notice<=UTC_TIMESTAMP() AND notified_at IS NULL ORDER BY next_notice LIMIT 20')->fetchAll();
$sent=$failed=0;
foreach($rows as $row) {
    $ref=$row['reference'];$attempt=(int)$row['attempts']+1;
    // Reservar con compare-and-swap antes de enviar, sin mantener una transacción durante mail().
    $claimed=q('UPDATE leads SET attempts=attempts+1,next_notice=DATE_ADD(UTC_TIMESTAMP(), INTERVAL 15 MINUTE) WHERE reference=? AND attempts=? AND next_notice<=UTC_TIMESTAMP() AND notified_at IS NULL',[$ref,$attempt-1])->rowCount();
    if (!$claimed) continue;
    $message="C.I. Centro recibió la solicitud de cotización $ref.\r\n\r\n"
        ."Abre el enlace e ingresa con tu cuenta autorizada para revisar la solicitud y actualizar su estado.\r\n"
        .$cfg['origin'].'/admin/solicitudes?ref='.$ref;
    try {
        $ok=mail($to,'C.I. Centro | Nueva solicitud '.$ref,$message,"Content-Type: text/plain; charset=UTF-8");
    } catch(Throwable $e){$ok=false;}
    if ($ok) {
        q('UPDATE leads SET notified_at=UTC_TIMESTAMP(),next_notice=NULL WHERE reference=? AND attempts=?',[$ref,$attempt]);
        $sent++;
    } else {
        $delay=min(86400,300*(2**min($attempt-1,9)));
        q('UPDATE leads SET next_notice=? WHERE reference=? AND attempts=?',[gmdate('Y-m-d H:i:s',time()+$delay),$ref,$attempt]);
        $failed++;
    }
}
echo "Aceptados: $sent. Pendientes de reintento: $failed.\n";
exit($failed?1:0);
