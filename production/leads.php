<?php
declare(strict_types=1);

// El controlador valida sesión y CSRF antes de llamar a leads_admin().
const LEADS_STAGES = [
    'recibida'=>'Recibida','viabilidad'=>'En evaluación','en_gestion'=>'En gestión',
    'propuesta'=>'Propuesta enviada','ganada'=>'Ganada','descartada'=>'Descartada'
];
const LEADS_FIELDS = [
    'empresa'=>'Empresa','nombre'=>'Contacto','email'=>'Correo','telefono'=>'Teléfono',
    'municipio'=>'Municipio','departamento'=>'Departamento','porConfirmar'=>'Ubicación por confirmar',
    'sede'=>'Sede','variasSedes'=>'Varias sedes','acceso'=>'Acceso','modalidad'=>'Servicio',
    'sector'=>'Sector','volumen'=>'Galones por entrega','frecuencia'=>'Frecuencia','fecha'=>'Fecha deseada',
    'notas'=>'Detalles','autorizacion'=>'Autorización de tratamiento'
];
// Las primeras columnas del CSV y el orden de los JSON anteriores se conservan.
const LEADS_SCOPE = ['linea'=>'Línea de negocio','alcance'=>'Alcance','especificacion'=>'Especificación'];
const LEADS_LINES = [
    'asesoria'=>['Asesoría','Necesidad de la empresa','Alcance estimado'],
    'acpm'=>['Suministro de ACPM','Equipos o puntos de entrega','Horario de recepción'],
    'almacenamiento'=>['Almacenamiento','Tipo de instalación','Capacidad o días de autonomía'],
    'mantenimiento'=>['Mantenimiento industrial','Equipo o instalación','Intervención requerida'],
    'respaldo'=>['Respaldo energético','Equipo o proceso que requiere respaldo','Potencia y autonomía'],
    'solar'=>['Energía solar','Consumo mensual de energía','Espacio disponible para los paneles'],
    'urea'=>['Urea','Uso o referencia del producto','Cantidad y presentación'],
    'lubricantes'=>['Lubricantes','Equipo y especificación','Cantidad y presentación'],
    'microfiltracion'=>['Microfiltración','Producto y condición actual','Volumen por depósito'],
    'suministros'=>['Suministros industriales','Producto o referencia','Cantidad y unidad de compra'],
    'calidad'=>['Calidad del combustible','Producto o referencia de entrega','Verificación o soporte requerido'],
    'formacion'=>['Formación','Tema u objetivo de la formación','Participantes y disponibilidad'],
    'ingenieria'=>['Almacenamiento y mantenimiento','Instalación o equipo','Alcance de la intervención']
];
function leads_document(array $input): array {
    $scoped=array_key_exists('linea',$input);
    $fields=$scoped?LEADS_FIELDS+LEADS_SCOPE:LEADS_FIELDS;
    $choices=[
        'modalidad'=>['maquina','tanque','asesoria','ingenieria','respaldo'],
        'sector'=>['mineria','infraestructura','industria','obra-civil','agro','avicola','transporte','energia','telecomunicaciones','comercio','otro'],
        'frecuencia'=>['Por definir','Entrega única','Diaria','Semanal','Quincenal','Mensual','Variable'],
        'volumen'=>['Por definir','Menos de 500','500 a menos de 1.000','1.000 a menos de 5.000','5.000 o más','No aplica']
    ];
    if ($scoped) {
        $line=$input['linea'];
        if (!is_string($line) || !isset(LEADS_LINES[$line])) throw new InvalidArgumentException();
        $choices['modalidad']=$line==='acpm'?['maquina','tanque','ambas','asesoria']:[$line];
        if ($line!=='acpm' && array_key_exists('volumen',$input)) throw new InvalidArgumentException();
        if (!in_array($line,['acpm','urea','lubricantes','suministros','respaldo','mantenimiento','ingenieria'],true)
            && array_key_exists('frecuencia',$input)) throw new InvalidArgumentException();
        if (in_array($line,['asesoria','solar','formacion'],true) && array_key_exists('acceso',$input)) throw new InvalidArgumentException();
    }
    if (array_diff_key($input,$fields,['interes'=>true]) || ($input['interes']??'')!=='') throw new InvalidArgumentException();
    $data=[];
    foreach ($fields as $k=>$label) {
        if ($scoped && in_array($k,['volumen','frecuencia','acceso'],true) && !array_key_exists($k,$input)) continue;
        if (in_array($k,['autorizacion','porConfirmar','variasSedes'],true)) {
            $v=$input[$k]??false;
            if (!is_bool($v)) throw new InvalidArgumentException();
        } else {
            $v=$input[$k]??(in_array($k,['frecuencia','volumen'],true)?'Por definir':'');
            $max=['notas'=>500,'email'=>254][$k]??120;
            if (!is_string($v) || mb_strlen($v,'UTF-8')>$max) throw new InvalidArgumentException();
            if ($k==='notas') $v=str_replace(["\r\n","\r"],"\n",$v);
            if (preg_match('/[\p{Cc}\p{Cf}]/u',$k==='notas'?str_replace("\n",'',$v):$v)) throw new InvalidArgumentException();
            $v=preg_replace('/^\s+|\s+$/u','',$v);
            if (isset($choices[$k]) && !in_array($v,$choices[$k],true)) throw new InvalidArgumentException();
        }
        $data[$k]=$v;
    }
    if (!$data['autorizacion'] || $data['empresa']==='' || $data['nombre']==='' ||
        (!$data['porConfirmar'] && ($data['municipio']==='' || $data['departamento']==='')) ||
        ($data['email']==='' && $data['telefono']==='')) throw new InvalidArgumentException();
    if ($data['email']!=='' && !filter_var($data['email'],FILTER_VALIDATE_EMAIL)) throw new InvalidArgumentException();
    $tel=$data['telefono'];
    if ($tel!=='' && (!preg_match('/^\+?[0-9 ()-]+$/D',$tel) || !preg_match('/^\d{7,15}$/D',preg_replace('/\D/','',$tel)))) throw new InvalidArgumentException();
    $date=$data['fecha'];
    if ($date!=='' && (!preg_match('/^(\d{4})-(\d\d)-(\d\d)$/D',$date,$parts) || !checkdate((int)$parts[2],(int)$parts[3],(int)$parts[1]))) throw new InvalidArgumentException();
    return $data;
}
function leads_response(int $status, array $data): void {
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    echo json_encode($data,JSON_UNESCAPED_UNICODE);
    exit;
}
function leads_replay(string $token, string $payload): void {
    $existing=q('SELECT reference,payload FROM leads WHERE token=?',[$token])->fetch();
    if (!$existing) return;
    if ($existing['payload']!==$payload) leads_response(409,['error'=>'La referencia de envío ya está en uso.']);
    leads_response(200,['reference'=>$existing['reference']]);
}
function leads_api(): void {
    global $cfg;
    if ($_SERVER['REQUEST_METHOD']!=='POST') {
        header('Allow: POST');
        leads_response(405,['error'=>'Método no admitido.']);
    }
    if (empty($cfg['origin']) || ($_SERVER['HTTP_ORIGIN']??'')!==$cfg['origin']) leads_response(403,['error'=>'Origen no admitido.']);
    if (strtolower(trim(explode(';',$_SERVER['CONTENT_TYPE']??'')[0]))!=='application/json') leads_response(415,['error'=>'Se requiere JSON.']);
    if ((int)($_SERVER['CONTENT_LENGTH']??0)>16384) leads_response(413,['error'=>'Solicitud demasiado extensa.']);
    try {
        throttle('solicitudes',25);
        if (is_file(__DIR__.'/cms.php')) {
            require_once __DIR__.'/cms.php';
            $catalog=cms_catalog();
            if (cms_preview()!=='') leads_response(403,['error'=>'Solicitud no disponible.']);
            $state=cms_get_public_state($catalog,'');
            if (!cms_active('/cotizar/',$catalog,$state)) {
                leads_response(403,['error'=>'Solicitud no disponible.']);
            }
        }
        $token=strtolower($_SERVER['HTTP_IDEMPOTENCY_KEY']??'');
        if (!preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/D',$token)) throw new InvalidArgumentException();
        $raw=file_get_contents('php://input',false,null,0,16385);
        if ($raw===false || strlen($raw)>16384) leads_response(413,['error'=>'Solicitud demasiado extensa.']);
        $input=json_decode($raw,true,5,JSON_THROW_ON_ERROR);
        if (!is_array($input)) throw new InvalidArgumentException();
        $data=leads_document($input);
        $payload=json_encode($data,JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR);
        if (isset($data['linea']) && !in_array($data['linea'],['asesoria','ingenieria'],true)
            && function_exists('cms_line_published') && !cms_line_published($data['linea'],$catalog,$state)) {
            leads_replay($token,$payload);
            leads_response(403,['error'=>'La línea de negocio no está disponible.']);
        }
        $today=(new DateTimeImmutable('now',new DateTimeZone('America/Bogota')))->format('Y-m-d');
        if ($data['fecha']!=='' && $data['fecha']<$today) {
            // Una respuesta perdida antes de medianoche se puede recuperar al día siguiente.
            leads_replay($token,$payload);
            leads_response(422,['field'=>'fecha','error'=>'Elige hoy o una fecha posterior, o deja la fecha en blanco.']);
        }
        $reference='CI-'.strtoupper(bin2hex(random_bytes(8)));
        $notice=empty($cfg['notify'])?null:gmdate('Y-m-d H:i:s');
        try {
            q('INSERT INTO leads (reference,token,payload,created_at,updated_at,next_notice) VALUES (?,?,?,UTC_TIMESTAMP(),UTC_TIMESTAMP(),?)',[$reference,$token,$payload,$notice]);
        } catch (PDOException $e) {
            // La clave única de MySQL también serializa dos reintentos simultáneos.
            if ((int)($e->errorInfo[1]??0)!==1062) throw $e;
            leads_replay($token,$payload);
            throw $e;
        }
        leads_response(201,['reference'=>$reference]);
    } catch (DomainException $e) {
        header('Retry-After: 600');leads_response(429,['error'=>'Espera diez minutos antes de reintentar.']);
    } catch (InvalidArgumentException | JsonException $e) {
        leads_response(400,['error'=>'Revisa los datos y la autorización.']);
    } catch (Throwable $e) {
        leads_response(503,['error'=>'No se confirmó el registro. Conserva los datos y vuelve a intentarlo.']);
    }
}
function leads_value($value): string {
    return is_bool($value)?($value?'Sí':'No'):(string)$value;
}
function leads_local(string $utc): string {
    return (new DateTimeImmutable($utc,new DateTimeZone('UTC')))->setTimezone(new DateTimeZone('America/Bogota'))->format('d/m/Y H:i');
}
function leads_csv($out,array $values): void {
    fputcsv($out,array_map(static function($v){
        $s=leads_value($v);
        return preg_match('/^[\s\p{Z}]*[=+@-]/u',$s)?"'".$s:$s;
    },$values),';','"','');
}
function leads_export(string $stage): void {
    audit('solicitudes.exportar',$stage?:'todas');
    // La fecha del archivo y el límite UTC corresponden al mismo instante.
    $cutoff=new DateTimeImmutable('now',new DateTimeZone('UTC'));
    $day=$cutoff->setTimezone(new DateTimeZone('America/Bogota'))->format('Ymd');
    // No acumular la descarga completa en el búfer de la vista.
    if (ob_get_level()>0 && (ob_get_status()['flags'] & PHP_OUTPUT_HANDLER_REMOVABLE)) ob_end_clean();
    header('Content-Type: text/csv; charset=utf-8');
    header('Content-Disposition: attachment; filename="solicitudes-'.$day.'.csv"');
    header('Cache-Control: private, no-store');
    $fp=fopen('php://output','wb');
    fwrite($fp,"\xEF\xBB\xBF");
    leads_csv($fp,array_merge(['Referencia','Fecha Colombia','Estado'],array_values(LEADS_FIELDS+LEADS_SCOPE)));
    $end=$cutoff->format('Y-m-d H:i:s'); $ref='~';
    do {
        $sql='SELECT reference,created_at,stage,payload FROM leads WHERE (created_at<? OR (created_at=? AND reference<?))';
        $params=[$end,$end,$ref];
        if ($stage!=='') { $sql.=' AND stage=?';$params[]=$stage; }
        $rows=q($sql.' ORDER BY created_at DESC,reference DESC LIMIT 200',$params)->fetchAll();
        foreach ($rows as $row) {
            $end=$row['created_at'];$ref=$row['reference'];
            $data=json_decode($row['payload'],true);
            $line=[$ref,leads_local($end),LEADS_STAGES[$row['stage']]];
            foreach (LEADS_FIELDS+LEADS_SCOPE as $k=>$label) $line[]=$data[$k]??'';
            leads_csv($fp,$line);
        }
    } while(count($rows)===200);
    fclose($fp);
    exit;
}
function leads_options(string $selected): string {
    $s='';
    foreach(LEADS_STAGES as $value=>$label) $s.='<option value="'.$value.'"'.($selected===$value?' selected':'').'>'.$label.'</option>';
    return $s;
}
function leads_admin(): void {
    global $db,$user;
    if (!in_array($user['role']??'',['admin','comercial'],true)) abort_http(403);
    $base='/admin/solicitudes';
    $filter=$_GET['estado']??'';
    if (!is_string($filter)||($filter!=='' && !isset(LEADS_STAGES[$filter]))) abort_http(400);
    $ref=$_GET['ref']??'';
    if (!is_string($ref)||($ref!=='' && !preg_match('/^CI-[0-9A-F]{16}$/D',$ref))) abort_http(400);
    $conflict=false;
    if ($_SERVER['REQUEST_METHOD']==='POST') {
        $action=$_POST['action']??'';
        if ($action==='export') leads_export($filter);
        $stage=$_POST['stage']??'';$rev=$_POST['revision']??'';
        if ($action!=='stage'||$ref===''||!is_string($stage)||!isset(LEADS_STAGES[$stage])||!is_string($rev)||!preg_match('/^\d{1,10}$/D',$rev)) abort_http(400);
        $db->beginTransaction();
        try {
            $saved=q('UPDATE leads SET stage=?,updated_at=UTC_TIMESTAMP(),revision=revision+1 WHERE reference=? AND revision=?',[$stage,$ref,(int)$rev])->rowCount();
            if ($saved) audit('solicitudes.'.$stage,$ref);
            $db->commit();
        } catch(Throwable $e) {
            if ($db->inTransaction()) $db->rollBack();
            throw $e;
        }
        if ($saved) redirect_to($base.'?ref='.$ref.'&ok=1');
        $conflict=true;
    }
    if ($ref!=='') {
        $lead=q('SELECT * FROM leads WHERE reference=?',[$ref])->fetch();
        if (!$lead) abort_http(404);
        $data=json_decode($lead['payload'],true);
        $notice=$lead['notified_at']?'Aceptado por el servidor de correo':($lead['next_notice']?'Pendiente de envío':'Sin aviso programado');
        echo '<a href="'.$base.'">← Todas las solicitudes</a><h2>'.h($ref).'</h2><p>Recibida '.leads_local($lead['created_at']).' · Hora de Colombia · '.$notice.'</p>';
        if ($conflict) echo '<p role="alert">Otro usuario modificó el estado. Revisa el valor actual antes de guardar.</p>';
        elseif (isset($_GET['ok'])) echo '<p role="status">Estado guardado.</p>';
        echo '<form method="post" action="'.$base.'?ref='.$ref.'" class="row">'.csrf().'<input type="hidden" name="action" value="stage"><input type="hidden" name="revision" value="'.(int)$lead['revision'].'"><label>Estado <select name="stage">'.leads_options($lead['stage']).'</select></label><button class="button">Guardar estado</button></form>';
        echo '<dl class="panel">';
        $fields=LEADS_FIELDS;
        if (isset(LEADS_LINES[$data['linea']??''])) {
            [$line,$scope,$spec]=LEADS_LINES[$data['linea']];
            if ($data['linea']!=='acpm') unset($fields['modalidad']);
            $fields=['linea'=>'Línea de negocio','alcance'=>$scope,'especificacion'=>$spec]+$fields;
            $data['linea']=$line;
        }
        foreach ($fields as $k=>$label) {
            if (!array_key_exists($k,$data)) continue;
            $value=leads_value($data[$k]);
            echo '<dt><strong>'.$label.'</strong></dt><dd>'.nl2br(h($value===''?'—':$value)).'</dd>';
        }
        echo '</dl>';
        return;
    }
    $where=$filter===''?'':' WHERE stage=?';$values=$filter===''?[]:[$filter];
    $count=(int)q('SELECT COUNT(*) FROM leads'.$where,$values)->fetchColumn();
    $pages=max(1,(int)ceil($count/30));$current=min($pages,max(1,(int)($_GET['pagina']??1)));
    $offset=30*($current-1);
    $list=q('SELECT reference,created_at,stage,payload FROM leads'.$where.' ORDER BY created_at DESC,reference DESC LIMIT 30 OFFSET '.$offset,$values);
    echo '<div class="row"><form method="get" action="'.$base.'"><label>Estado <select name="estado"><option value="">Todos</option>'.leads_options($filter).'</select></label> <button class="button">Filtrar</button></form>';
    if ($count) echo '<form method="post" action="'.$base.'?estado='.$filter.'">'.csrf().'<input type="hidden" name="action" value="export"><button class="button secondary">Descargar CSV del filtro</button></form>';
    echo '</div><p class="muted">'.$count.' solicitudes · Hora de Colombia</p>';
    if (!$count) echo '<p class="panel">No se encontraron solicitudes con este filtro.</p>';
    while($r=$list->fetch()){
        $d=json_decode($r['payload'],true);
        $overview=[LEADS_LINES[$d['linea']??''][0]??$d['modalidad'],$d['municipio']?:'Lugar por confirmar'];
        foreach (['volumen','frecuencia'] as $k) if (isset($d[$k]) && !in_array($d[$k],['Por definir','No aplica'],true)) $overview[]=$d[$k];
        echo '<article class="panel"><h2><a href="'.$base.'?ref='.h($r['reference']).'">'.h($d['empresa']).'</a></h2><p>'.h($r['reference']).' · '.leads_local($r['created_at']).' · '.LEADS_STAGES[$r['stage']].'</p><p>'.h(implode(' · ',$overview)).'</p></article>';
    }
    if ($pages>1) {
        $url=$base.'?estado='.$filter.'&amp;pagina=';
        echo '<nav class="row" aria-label="Páginas de solicitudes">'.($current>1?'<a href="'.$url.($current-1).'">Anterior</a>':'').'<span>'.$current.' de '.$pages.'</span>'.($current<$pages?'<a href="'.$url.($current+1).'">Siguiente</a>':'').'</nav>';
    }
}
