<?php
declare(strict_types=1);

// Ejecutar una sola vez en el sitio existente, desde CLI con db.php y cms.php.
// La transacción y su confirmación corresponden al proceso que instala los archivos.
function cms_publish_portfolio(array $catalog): array {
    global $db;
    if (PHP_SAPI!=='cli' || !$db->inTransaction()) throw new LogicException('Se requiere una transacción de instalación.');
    $routes=[
        'acpm'=>'suministro-de-acpm','almacenamiento'=>'almacenamiento-de-combustible',
        'mantenimiento'=>'mantenimiento-industrial','solar'=>'paneles-solares',
        'suministros'=>'suministros-industriales','formacion'=>'formacion',
        'calidad'=>'control-de-calidad','lubricantes'=>'lubricantes',
        'urea'=>'urea','microfiltracion'=>'microfiltracion',
    ];
    foreach ($routes as $key=>$slug) {
        $route='/soluciones/'.$slug.'/';
        if (($catalog['pages'][$route]['service']??null)!==$key) throw new DomainException('Catálogo de servicios incompleto.');
        $routes[$key]=$route;
    }
    $head=cms_head(true);
    $ids=[];
    foreach (['published'=>'publicada','draft'=>'borrador'] as $column=>$kind) {
        $id=(int)$head[$column];
        if (isset($ids[$id])) continue;
        $raw=q('SELECT snapshot FROM cms_versions WHERE id=?',[$id])->fetchColumn();
        $state=json_decode($raw,true,32,JSON_THROW_ON_ERROR);
        if (!isset($state['pages']['/soluciones/']['on'])) throw new DomainException('No se encontró el estado de Soluciones.');
        $added=0;
        foreach ($routes as $route) {
            if (!array_key_exists($route,$state['pages'])) {
                $state['pages'][$route]=['on'=>(bool)$state['pages']['/soluciones/']['on']];
                $added++;
            }
        }
        if (!$added) {
            $ids[$id]=$id;
            continue;
        }
        q('INSERT INTO cms_versions(kind,author_id,created_at,summary,snapshot) VALUES(?,NULL,UTC_TIMESTAMP(),?,?)',
            [$kind,'Portafolio de servicios · '.$added.' páginas incorporadas a la versión '.$id,
             json_encode($state,JSON_THROW_ON_ERROR|JSON_UNESCAPED_UNICODE)]);
        $ids[$id]=(int)$db->lastInsertId();
    }
    $new=['draft'=>$ids[$head['draft']],'published'=>$ids[$head['published']]];
    if ($new!=$head) q('UPDATE cms_head SET draft=?,published=? WHERE id=1',[$new['draft'],$new['published']]);
    return $new;
}
