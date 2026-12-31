<?php
declare(strict_types=1);

// Los dos dominios comparten la cola. Un solo destino para las solicitudes comerciales.
function leads_delivery(array $cfg): array {
    $origin=$cfg['origin'];
    if (in_array($origin,['https://cicentro.com.co','https://portalci.rayogestion.com'],true)) {
        return ['https://cicentro.com.co','lidercomercial@cicentro.com.co'];
    }
    $recipients=$cfg['notify']??[];
    foreach ($recipients as $mail) {
        if (!is_string($mail) || !filter_var($mail,FILTER_VALIDATE_EMAIL) || preg_match('/[\r\n,]/',$mail))
            throw new RuntimeException('Destino de aviso inválido.');
    }
    return [$origin,implode(',',array_unique($recipients))];
}
function leads_notify(?string $reference=null): array {
    global $cfg;
    [$origin,$to]=leads_delivery($cfg);
    if ($to==='') throw new RuntimeException('Sin destinatario comercial.');
    $where=$reference!==null?' AND reference=?':'';
    $rows=q('SELECT reference,attempts FROM leads WHERE next_notice<=UTC_TIMESTAMP() AND notified_at IS NULL'.$where.' ORDER BY next_notice LIMIT 20',$reference===null?[]:[$reference])->fetchAll();
    $sent=$failed=0;
    foreach($rows as $row) {
        $ref=$row['reference'];$attempt=(int)$row['attempts']+1;
        // Reservar con compare-and-swap antes de enviar, sin mantener una transacción durante mail().
        $claimed=q('UPDATE leads SET attempts=attempts+1,next_notice=DATE_ADD(UTC_TIMESTAMP(), INTERVAL 15 MINUTE) WHERE reference=? AND attempts=? AND next_notice<=UTC_TIMESTAMP() AND notified_at IS NULL',[$ref,$attempt-1])->rowCount();
        if (!$claimed) continue;
        $message="C.I. Centro recibió la solicitud de cotización $ref.\r\n\r\n"
            ."Abre el enlace e ingresa con tu cuenta autorizada para revisar la solicitud y actualizar su estado.\r\n"
            .$origin.'/admin/solicitudes?ref='.$ref;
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
    return [$sent,$failed];
}
