<?php
declare(strict_types=1);
require_once __DIR__.'/leads.php';

/**
 * Una solicitud pertenece al día en que se creó (hora de Colombia), con su
 * estado actual. No existe historial completo de etapas ni de cobros. No se
 * presupone que una ganada pasó por propuesta ni que su valor fue facturado.
 * El controlador de administración verifica permisos y CSRF antes de escribir.
 */
function ic_intervalo_utc(string $desde, string $hasta): array {
    if (!preg_match('/^\d{4}-\d{2}-\d{2}$/D',$desde) || !preg_match('/^\d{4}-\d{2}-\d{2}$/D',$hasta)) {
        throw new DomainException('Revisa el intervalo de fechas.');
    }
    $co = new DateTimeZone('America/Bogota');
    $utc = new DateTimeZone('UTC');
    $inicio = DateTimeImmutable::createFromFormat('!Y-m-d', $desde, $co);
    $fin = DateTimeImmutable::createFromFormat('!Y-m-d', $hasta, $co);
    if (!$inicio || !$fin || $inicio->format('Y-m-d') !== $desde || $fin->format('Y-m-d') !== $hasta
        || $inicio > $fin || $desde < '1000-01-01' || $hasta >= '9999-12-31') {
        throw new DomainException('Revisa el intervalo de fechas.');
    }
    return [$inicio->setTimezone($utc)->format('Y-m-d H:i:s'),
            $fin->modify('+1 day')->setTimezone($utc)->format('Y-m-d H:i:s')];
}

function ic_tablas_ventas(PDO $db): array {
    $tables = $db->query("SELECT TABLE_NAME FROM information_schema.TABLES
        WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME IN ('leads','lead_attribution','lead_won_values')");
    return array_fill_keys($tables->fetchAll(PDO::FETCH_COLUMN), true);
}

function ic_fila_ventas(string $id, string $nombre): array {
    return ['id'=>$id, 'nombre'=>$nombre, 'solicitudes'=>0, 'atribuidas'=>0,
        'con_valor'=>0, 'cop'=>null, 'tasa'=>null, 'interes'=>0, 'sin_etapa'=>0]
        + array_fill_keys(array_keys(LEADS_STAGES), 0);
}

function ic_acumular_ventas(array &$fila, array $grupo, bool $atribuida): void {
    $n = (int)$grupo['cantidad'];
    $fila['solicitudes'] += $n;
    $fila['interes'] += $n;
    $fila[isset(LEADS_STAGES[$grupo['stage']]) ? $grupo['stage'] : 'sin_etapa'] += $n;
    if ($atribuida) $fila['atribuidas'] += $n;
    if ($grupo['con_valor'] > 0) {
        $fila['con_valor'] += (int)$grupo['con_valor'];
        $monto = ($fila['cop'] ?? 0) + $grupo['suma_cop'];
        if (!is_int($monto)) throw new DomainException('El total en pesos supera el límite. Reduce el periodo.');
        $fila['cop'] = $monto;
    }
    $fila['tasa'] = round(100 * $fila['ganada'] / $fila['solicitudes'], 2);
}

function ic_metricas(PDO $db, string $desde, string $hasta): array {
    $limites = ic_intervalo_utc($desde, $hasta);
    $tablas = ic_tablas_ventas($db);
    $datos = ['disponible'=>isset($tablas['leads']), 'atribucion'=>isset($tablas['lead_attribution']),
        'valores'=>isset($tablas['lead_won_values']), 'total'=>ic_fila_ventas('total','Total'),
        'servicios'=>[], 'sectores'=>[], 'fuentes'=>[], 'paginas'=>[]];
    if (!$datos['disponible']) return $datos;

    // Una fila por referencia en cada tabla auxiliar. Extraer únicamente los
    // códigos necesarios en MySQL evita leer contactos, observaciones o notas.
    $origen = $datos['atribucion'] ? 'a.source AS canal,a.landing AS anterior' : 'NULL AS canal,NULL AS anterior';
    $valor = $datos['valores'] ? 'COUNT(v.amount_cop) AS con_valor,SUM(v.amount_cop) AS suma_cop'
                                : '0 AS con_valor,NULL AS suma_cop';
    $uniones = $datos['atribucion'] ? 'LEFT JOIN lead_attribution a ON a.reference=l.reference ' : '';
    if ($datos['valores']) {
        $uniones .= "LEFT JOIN lead_won_values v ON v.reference=l.reference AND l.stage='ganada' AND v.amount_cop>0 ";
    }
    $sql = <<<SQL
        SELECT l.stage,
            IF(JSON_VALID(l.payload),JSON_UNQUOTE(JSON_EXTRACT(l.payload,'$.linea')),NULL) AS linea,
            IF(JSON_VALID(l.payload),JSON_UNQUOTE(JSON_EXTRACT(l.payload,'$.modalidad')),NULL) AS modalidad,
            IF(JSON_VALID(l.payload),JSON_UNQUOTE(JSON_EXTRACT(l.payload,'$.sector')),NULL) AS sector,
            IF(JSON_VALID(l.payload),JSON_UNQUOTE(JSON_EXTRACT(l.payload,'$.adicionales[*].linea')),NULL) AS extras,
            $origen,$valor,COUNT(*) AS cantidad
        FROM leads l $uniones
        WHERE l.created_at>=? AND l.created_at<?
        GROUP BY l.stage,linea,modalidad,sector,extras,canal,anterior
        SQL;
    $query = $db->prepare($sql);
    $query->execute($limites);
    while ($g = $query->fetch(PDO::FETCH_ASSOC)) {
        // Formularios anteriores a la selección múltiple solo tenían modalidad.
        $linea = $g['linea'] ?? match ($g['modalidad']) {
            'maquina','tanque','ambas'=>'acpm',
            'asesoria','ingenieria','respaldo'=>$g['modalidad'],
            default=>'sin_linea'
        };
        if (!isset(LEADS_LINES[$linea])) $linea = 'sin_linea';
        $sector = isset(LEADS_SECTORS[$g['sector']]) ? $g['sector'] : 'sin_sector';
        $atribuida = isset(LEADS_SOURCES[$g['canal']]);
        $fuente = $atribuida ? $g['canal'] : 'sin_atribucion';
        $ruta = $atribuida ? (string)$g['anterior'] : '';
        $valida = leads_channel_path($ruta);
        $pagina = $valida ? $ruta : 'sin_pagina';
        ic_acumular_ventas($datos['total'], $g, $atribuida);
        $cortes = [
            'servicios'=>[$linea, LEADS_LINES[$linea][0] ?? 'Sin línea'],
            'sectores'=>[$sector, LEADS_SECTORS[$sector] ?? 'Sin sector'],
            'fuentes'=>[$fuente, LEADS_SOURCES[$fuente] ?? 'Sin atribución'],
            'paginas'=>[$pagina, $valida ? $ruta : 'Sin página anterior']
        ];
        foreach ($cortes as $corte=>[$id,$nombre]) {
            $datos[$corte][$id] ??= ic_fila_ventas($id, $nombre);
            ic_acumular_ventas($datos[$corte][$id], $g, $atribuida);
        }
        // El interés suma también líneas adicionales, sin repetir la solicitud
        // en el denominador de conversión ni asignarle varias veces su valor.
        $vistas = [$linea=>true];
        $extras = json_decode((string)$g['extras'],true);
        if (!is_array($extras)) continue;
        foreach ($extras as $otra) {
            if (!is_string($otra) || isset($vistas[$otra]) || !isset(LEADS_LINES[$otra])) continue;
            $vistas[$otra] = true;
            $datos['servicios'][$otra] ??= ic_fila_ventas($otra, LEADS_LINES[$otra][0]);
            $datos['servicios'][$otra]['interes'] += (int)$g['cantidad'];
        }
    }
    foreach (['servicios','sectores','fuentes','paginas'] as $corte) {
        usort($datos[$corte], static fn($a,$b)=>$b['interes'] <=> $a['interes']
            ?: $b['solicitudes'] <=> $a['solicitudes'] ?: strcmp($a['nombre'],$b['nombre']));
    }
    return $datos;
}

// El retiro conserva la versión para impedir que una pestaña anterior
// restaure el valor eliminado. Ninguna escritura cambia el estado de la solicitud.
function ic_valor_instalar(PDO $db): void {
    $db->exec("CREATE TABLE IF NOT EXISTS lead_won_values (
        reference CHAR(19) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
        amount_cop BIGINT UNSIGNED NULL,
        revision INT UNSIGNED NOT NULL,
        updated_at DATETIME NOT NULL,
        FOREIGN KEY (reference) REFERENCES leads(reference) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci");
}

function ic_valor_referencia(string $referencia): void {
    if (!preg_match('/^CI-[A-F0-9]{16}$/D',$referencia)) throw new DomainException('Revisa la referencia.');
}

function ic_valor_actual(PDO $db,string $referencia): array {
    ic_valor_referencia($referencia);
    if (!isset(ic_tablas_ventas($db)['lead_won_values'])) return ['cop'=>null, 'revision'=>0];
    $q = $db->prepare("SELECT v.amount_cop,v.revision FROM lead_won_values v
        JOIN leads l ON l.reference=v.reference WHERE v.reference=? AND l.stage='ganada'");
    $q->execute([$referencia]);
    $fila = $q->fetch(PDO::FETCH_ASSOC);
    return ['cop'=>isset($fila['amount_cop']) ? (int)$fila['amount_cop'] : null,
            'revision'=>(int)($fila['revision'] ?? 0)];
}

function ic_valor_leer(PDO $db,string $referencia): ?int {
    return ic_valor_actual($db,$referencia)['cop'];
}

function ic_valor_revision(PDO $db,string $referencia): int {
    return ic_valor_actual($db,$referencia)['revision'];
}

function ic_valor_guardar(PDO $db,string $referencia,?int $cop,int $revision): void {
    ic_valor_referencia($referencia);
    if ($revision<0 || ($cop!==null && ($cop<1 || $cop>999999999999999))) {
        throw new DomainException('Ingresa un valor positivo en pesos colombianos, sin decimales.');
    }
    if (!isset(ic_tablas_ventas($db)['lead_won_values'])) throw new DomainException('Habilita el registro de valores.');
    $propia = !$db->inTransaction();
    if ($propia) $db->beginTransaction();
    try {
        $q = $db->prepare('SELECT stage FROM leads WHERE reference=? FOR UPDATE');
        $q->execute([$referencia]);
        if ($q->fetchColumn()!=='ganada') throw new DomainException('Solo se valoran solicitudes ganadas.');
        $q = $db->prepare('SELECT revision FROM lead_won_values WHERE reference=? FOR UPDATE');
        $q->execute([$referencia]);
        if ((int)$q->fetchColumn()!==$revision) {
            throw new DomainException('El valor cambió desde la última consulta. Actualiza la página.');
        }
        if (!$revision && $cop===null) throw new DomainException('No hay valor para retirar.');
        $q = $db->prepare($revision===0
            ? 'INSERT INTO lead_won_values(amount_cop,reference,revision,updated_at) VALUES(?,?,1,UTC_TIMESTAMP())'
            : 'UPDATE lead_won_values SET amount_cop=?,revision=revision+1,updated_at=UTC_TIMESTAMP() WHERE reference=?');
        $q->execute([$cop,$referencia]);
        if ($propia) $db->commit();
    } catch (Throwable $e) {
        if ($propia && $db->inTransaction()) $db->rollBack();
        throw $e;
    }
}

function ic_valores_ganadas(PDO $db,string $desde,string $hasta,int $pagina=1): array {
    $limites = ic_intervalo_utc($desde,$hasta);
    $tablas = ic_tablas_ventas($db);
    if (!isset($tablas['leads'],$tablas['lead_won_values'])) return [];
    $offset = (max(1,min($pagina,intdiv(PHP_INT_MAX,20)))-1)*20;
    $q = $db->prepare("SELECT l.reference,l.created_at,v.amount_cop,v.revision FROM leads l
        LEFT JOIN lead_won_values v ON v.reference=l.reference
        WHERE l.stage='ganada' AND l.created_at>=? AND l.created_at<?
        ORDER BY l.created_at DESC,l.reference DESC LIMIT 20 OFFSET $offset");
    $q->execute($limites);
    $co = new DateTimeZone('America/Bogota');
    $utc = new DateTimeZone('UTC');
    $salida = [];
    while ($r = $q->fetch(PDO::FETCH_ASSOC)) {
        $fecha = new DateTimeImmutable($r['created_at'],$utc);
        $salida[] = ['referencia'=>$r['reference'],'fecha'=>$fecha->setTimezone($co)->format('Y-m-d'),
            'cop'=>isset($r['amount_cop']) ? (int)$r['amount_cop'] : null, 'revision'=>(int)($r['revision']??0)];
    }
    return $salida;
}
