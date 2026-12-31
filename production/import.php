<?php
declare(strict_types=1);

/** Identidad estable entre el XLSX, una carga manual y un corte anterior. */
function pulso_equipment_id(string $destination): string
{
    return preg_replace('/[\s\-\x{2010}-\x{2015}\x{2212}]+/u', '', mb_strtoupper($destination,'UTF-8'));
}

function pulso_delivery_key(string $day, string $clock, string $dest, string $receipt): string
{
    // Un mismo recibo admite varios equipos o varias horas de carga. Dos filas
    // para el mismo equipo en el mismo segundo requieren aclaración, incluso si
    // cambian los galones, el frente u otro dato accesorio.
    return hash('sha256', implode("\0", [$day,$clock,pulso_equipment_id($dest),strtoupper($receipt)]), true);
}

/**
 * Carga de cortes completos por proyecto. El controlador comprueba acceso y CSRF.
 * Un lote queda en borrador. La publicación reemplaza el corte activo del proyecto.
 * source_ref identifica la fila de origen, nunca sirve como número de tirilla.
 * odometer es texto interno opcional. No se interpreta ni distingue entregas.
 */
function ingest(PDO $db, int $project, string $file, int $actor): int
{
    if ($project < 1 || $actor < 1 || PHP_INT_SIZE < 8) {
        throw new DomainException('Revise el proyecto y el usuario de la importación.');
    }
    if ($db->inTransaction()) {
        throw new DomainException('Termine la operación en curso antes de importar.');
    }
    if (strpos($file, "\0") !== false || strpos($file, '://') !== false || !is_file($file)
        || !is_readable($file) || !($stream = @fopen($file, 'rb'))) {
        throw new DomainException('No se pudo abrir el CSV.');
    }
    $header = ['source_ref','delivered_on','delivered_time','front','destination',
        'gallons','remision','ticket','odometer','receipt'];
    $limit = 24 * 1024 * 1024;
    $maxMills = 999999999999999999;
    $transaction = false;
    $oldMode = $db->getAttribute(PDO::ATTR_ERRMODE);
    try {
        $stat = fstat($stream);
        if (!$stat || !$stat['size'] || $stat['size'] > $limit) {
            throw new DomainException('El CSV debe contener datos y ocupar como máximo 24 MiB.');
        }
        $digest = hash_init('sha256');
        $line = 0;
        $seenRefs = [];
        $datesByReference = [];
        $today = (new DateTimeImmutable('now', new DateTimeZone('America/Bogota')))->format('Y-m-d');
        $seenContent = [];
        $total = 0;
        $count = 0;
        // Una línea por registro. Se permiten comas entre comillas y comillas dobles escapadas.
        $width = 0;
        $parse = static function (string $raw, int $n) use (&$width): array {
            $s = rtrim($raw, "\r\n");
            if ($n === 1 && substr($s, 0, 3) === "\xEF\xBB\xBF") {
                $s = substr($s, 3);
            }
            if (strlen($s) > 4096 || !preg_match('//u', $s) || preg_match('/[\p{Cc}\p{Cf}]/u', $s)
                || !preg_match('/\A(?:"(?:[^"]++|"")*"|[^",]*+)(?:,(?:"(?:[^"]++|"")*"|[^",]*+)){8,9}\z/', $s)) {
                throw new DomainException("Fila $n. Se requieren nueve o diez campos CSV válidos en UTF-8.");
            }
            $row = str_getcsv($s, ',', '"', '');
            if ($n === 1) $width = count($row);
            if (count($row) !== $width) {
                throw new DomainException("Fila $n. Cantidad de columnas incorrecta.");
            }
            if ($width === 9) array_splice($row, 8, 0, [$n === 1 ? 'odometer' : '']);
            // Conservar el valor original de la medición, incluidas cadenas sin interpretar.
            $normalized = array_map('trim', $row);
            if ($n > 1) $normalized[8] = $row[8];
            return $normalized;
        };
        $format = static function (int $mills): string {
            return intdiv($mills, 1000) . '.' . str_pad((string)($mills % 1000), 3, '0', STR_PAD_LEFT);
        };
        // Primera pasada sin bloqueo SQL. Ningún dato se inserta hasta validar todo.
        while (($raw = fgets($stream, 4100)) !== false) {
            hash_update($digest, $raw);
            ++$line;
            if ($line > 30001 || ftell($stream) > $limit) {
                throw new DomainException('Máximo 30.000 entregas y 24 MiB por archivo.');
            }
            $row = $parse($raw, $line);
            if ($line === 1) {
                if ($row !== $header) {
                    throw new DomainException('Encabezado no válido. Use la plantilla de entregas en el orden indicado.');
                }
                continue;
            }
            [$ref,$day,$clock,$front,$dest,$qty,$rem,$ticket,$meter,$receipt] = $row;
            foreach ([0=>160,3=>160,4=>160,6=>64,7=>64,8=>64,9=>64] as $pos=>$len) {
                if (!preg_match('/\A.{0,' . $len . '}\z/u', $row[$pos])
                    || ($pos!==8 && preg_match('/\A\s*[=+@-]/u', $row[$pos]))) {
                    throw new DomainException("Fila $line. Revise el campo " . $header[$pos] . '.');
                }
            }
            if ($ref === '' || $dest === '' || preg_match('/^\s*$/u', $ref) || preg_match('/^\s*$/u', $dest)) {
                throw new DomainException("Fila $line. Faltan el identificador de origen o el destino.");
            }
            if (!preg_match('/[1-9]/', $dest) || !preg_match('/[a-z]/i', $dest)
                || preg_match('~\b(?:SIN|N/?A|S/?N|NN|DESCONOCID[OA]|VARIOS|PENDIENTE|OTROS?|PRUEBA|GEN[EÉ]RICO|CANECA|CANECAS|BID[OÓ]N|RECIPIENTE|TAMBOR|TANQUEO|GALONES?)\b~iu', $dest)) {
                throw new DomainException("Fila $line. Indique el código de destino verificado.");
            }
            if ($day > $today || !preg_match('/\A[1-9]\d{3}-\d{2}-\d{2}\z/', $day)
                || !checkdate((int)substr($day, 5, 2), (int)substr($day, 8), (int)substr($day, 0, 4))) {
                throw new DomainException("Fila $line. Revise la fecha en formato AAAA-MM-DD.");
            }
            if (!preg_match('/\A(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d\z/', $clock)) {
                throw new DomainException("Fila $line. Se requiere la hora en formato HH:MM:SS.");
            }
            if (!preg_match('~\A(?:[1-9][0-9]{0,4}|[A-Za-z][A-Za-z0-9._/-]{0,62}[0-9])\z~', $rem)
                || !preg_match('/[1-9]/', $rem) || $receipt !== $rem) {
                throw new DomainException("Fila $line. Se requiere una remisión válida idéntica al recibo.");
            }
            $docKey = strtoupper($rem);
            if (isset($datesByReference[$docKey]) && $datesByReference[$docKey] !== $day) {
                throw new DomainException("Fila $line. La misma remisión aparece en fechas distintas.");
            }
            $datesByReference[$docKey] = $day;
            if (!preg_match('/\A\d{1,15}(?:\.\d{1,3})?\z/', $qty)) {
                throw new DomainException("Fila $line. Se requiere volumen positivo, con punto y hasta tres decimales.");
            }
            [$whole,$fraction] = array_pad(explode('.', $qty, 2), 2, '');
            $mills = ((int)$whole) * 1000 + (int)str_pad($fraction, 3, '0');
            if ($mills <= 0 || $total > $maxMills - $mills) {
                throw new DomainException("Fila $line. Revise el volumen positivo y el acumulado.");
            }
            $total += $mills;
            $refKey = strtolower($ref);
            if (isset($seenRefs[$refKey])) {
                throw new DomainException("Fila $line. Identificador de origen repetido.");
            }
            $seenRefs[$refKey] = true;
            $key = pulso_delivery_key($day,$clock,$dest,$docKey);
            if (isset($seenContent[$key])) {
                throw new DomainException("Fila $line. El mismo equipo, recibo, fecha y hora aparecen en las filas {$seenContent[$key]} y $line. Revise ambas entregas.");
            }
            $seenContent[$key] = $line;
            ++$count;
        }
        if (!feof($stream) || !$count || !rewind($stream)) {
            throw new DomainException('No se pudo validar el archivo completo o faltan entregas.');
        }
        unset($seenContent, $seenRefs);
        $hash = hash_final($digest);
        $db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
        $db->beginTransaction();
        $transaction = true;
        $lock = $db->prepare('SELECT id FROM projects WHERE id=? FOR UPDATE');
        $lock->execute([$project]);
        if (!$lock->fetchColumn()) {
            throw new DomainException('El proyecto no existe.');
        }
        $lookup = $db->prepare('SELECT id FROM batches WHERE project_id=? AND file_hash=?');
        $lookup->execute([$project, $hash]);
        $previous = $lookup->fetchColumn();
        if ($previous !== false) {
            $db->commit();
            $transaction = false;
            return (int)$previous;
        }
        // Se omiten los lotes anteriores del mismo proyecto. Publicar requiere revalidar conflictos.
        foreach (array_chunk(array_keys($datesByReference), 500) as $refs) {
            $other = $db->prepare("SELECT 1 FROM deliveries d
                JOIN batches b ON b.id=d.batch_id AND b.project_id=d.project_id
                WHERE b.status='published' AND d.project_id<>?
                AND d.remision IN (" . implode(',', array_fill(0, count($refs), '?')) . ") LIMIT 1");
            $other->execute(array_merge([$project], array_map('strval', $refs)));
            if ($other->fetchColumn()) {
                throw new DomainException('Hay una remisión utilizada por otro proyecto publicado. Revise el origen del lote.');
            }
        }
        $db->prepare("INSERT INTO batches (project_id,file_hash,status,created_by,row_count,volume)
            VALUES (?,?,'draft',?,?,?)")->execute([$project,$hash,$actor,$count,$format($total)]);
        $id = (int)$db->lastInsertId();
        if (!$id) {
            throw new DomainException('No se pudo reservar el lote.');
        }
        $insert = 'INSERT INTO deliveries (project_id,delivered_on,delivered_time,front,destination,gallons,remision,ticket,odometer,batch_id,source_ref,receipt) VALUES ';
        $part = [];
        $chunkSize = 250;
        $digest = hash_init('sha256');
        $n = 0;
        while (($raw = fgets($stream, 4100)) !== false) {
            hash_update($digest, $raw);
            if (++$n === 1) continue;
            if ($n > $line) throw new DomainException('El CSV cambió durante la carga.');
            [$ref,$day,$clock,$front,$dest,$qty,$rem,$ticket,$meter,$receipt] = $parse($raw, $n);
            array_push($part,$project,$day,$clock,$front === '' ? null : $front,$dest,$qty,$rem,$ticket === '' ? null : $ticket,
                $meter === '' ? null : $meter,$id,$ref,$receipt);
            if (count($part) === $chunkSize*12 || $n === $line) {
                $values = implode(',', array_fill(0, intdiv(count($part),12), '(?,?,?,?,?,?,?,?,?,?,?,?)'));
                $db->prepare($insert . $values)->execute($part);
                $part = [];
            }
        }
        if (!feof($stream) || $part || $n !== $line || !hash_equals($hash,hash_final($digest))) {
            throw new DomainException('El CSV cambió durante la carga. Vuelva a seleccionarlo.');
        }
        $check = $db->prepare('SELECT COUNT(*),SUM(gallons) FROM deliveries WHERE project_id=? AND batch_id=?');
        $check->execute([$project,$id]);
        $saved = $check->fetch(PDO::FETCH_NUM);
        if (!$saved || (int)$saved[0] !== $count || (string)$saved[1] !== $format($total)) {
            throw new DomainException('El conteo o el volumen grabado difiere del CSV. Se revirtió la carga.');
        }
        $db->commit();
        $transaction = false;
        return $id;
    } catch (Throwable $e) {
        if ($transaction && $db->inTransaction()) {
            $db->rollBack();
        }
        if ($e instanceof DomainException) throw $e;
        throw new DomainException('No se pudo guardar el corte completo. Revise el formato y el proyecto.');
    } finally {
        fclose($stream);
        $db->setAttribute(PDO::ATTR_ERRMODE, $oldMode);
    }
}
