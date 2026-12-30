<?php
declare(strict_types=1);

/**
 * Registro privado de secciones de consulta. Solo se inscriben funciones PHP
 * ya implementadas y revisadas, con la clave exacta de client_modules.
 * El código y el permiso del cliente son independientes. Una fila en la BD
 * no define una ruta, un nombre de archivo ni una función ejecutable.
 *
 * Cada función recibe el contexto de un proyecto y su lote publicado.
 * Los futuros endpoints de descarga necesitarán su propia comprobación de
 * permiso de exportación. Una sección de lectura no habilita esas descargas.
 */
const CI_PULSO_SECTIONS = [];

function ci_pulso_sections(PDO $db, array $actor, array $scope): void
{
    if (!CI_PULSO_SECTIONS || count($scope)!==1 || ($actor['role']??'')!=='cliente'
        || !isset($actor['id'],$actor['epoch'])) return;

    $stmt = $db->prepare("SELECT m.module_key,p.client_id,p.id AS project_id,b.id AS batch_id
        FROM projects p
        JOIN batches b ON b.project_id=p.id AND b.status='published'
        JOIN grants_project g ON g.project_id=p.id
        JOIN users u ON u.id=g.user_id AND u.role='cliente' AND u.enabled=1 AND u.password_hash IS NOT NULL
        JOIN client_modules m ON m.client_id=p.client_id AND m.enabled=1
        WHERE p.id=? AND u.id=? AND u.epoch=? ORDER BY m.module_key");
    $stmt->execute([array_key_first($scope),$actor['id'],$actor['epoch']]);
    $grants = $stmt->fetchAll(PDO::FETCH_ASSOC);
    if (count(array_unique(array_column($grants,'batch_id')))!==1) return;
    foreach ($grants as $grant) {
        $render = CI_PULSO_SECTIONS[$grant['module_key']]??null;
        if (is_callable($render)) $render($db,$grant);
    }
}
