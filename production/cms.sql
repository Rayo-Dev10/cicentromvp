CREATE TABLE IF NOT EXISTS cms_versions (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    kind VARCHAR(20) NOT NULL,
    author_id BIGINT UNSIGNED NULL,
    created_at DATETIME NOT NULL,
    summary VARCHAR(255) NOT NULL,
    snapshot MEDIUMTEXT NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE IF NOT EXISTS cms_head (
    id TINYINT UNSIGNED PRIMARY KEY,
    draft BIGINT UNSIGNED NOT NULL,
    published BIGINT UNSIGNED NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO cms_versions(id,kind,author_id,created_at,summary,snapshot)
VALUES(1,'publicada',NULL,UTC_TIMESTAMP(),'Contenido inicial aprobado','{"modules":{"pqr":true,"sectores":true,"casos":true,"guias":true,"universidad":true,"pulso":false,"tienda":false},"pages":{"/tienda/":{"on":false},"/":{"on":true},"/soluciones/":{"on":true},"/soluciones/acpm-a-boca-de-maquina/":{"on":true},"/soluciones/acpm-a-tanque/":{"on":true},"/soluciones/almacenamiento-y-mantenimiento/":{"on":true},"/soluciones/respaldo-energetico/":{"on":true},"/sectores/":{"on":true},"/sectores/mineria/":{"on":true},"/sectores/infraestructura/":{"on":true},"/sectores/industria/":{"on":true},"/sectores/obra-civil/":{"on":true},"/sectores/agro/":{"on":true},"/sectores/avicola/":{"on":true},"/sectores/transporte/":{"on":true},"/sectores/energia/":{"on":true},"/sectores/telecomunicaciones/":{"on":true},"/sectores/comercio/":{"on":true},"/como-entregamos/":{"on":true},"/experiencia/":{"on":true},"/pulso/":{"on":true},"/empresa/":{"on":true},"/cobertura/":{"on":true},"/cotizar/":{"on":true},"/atencion/":{"on":true},"/compras/ficha-de-proveedor/":{"on":true},"/guias/":{"on":true},"/guias/solicitar-acpm-para-obra/":{"on":true},"/guias/conciliar-entregas/":{"on":true},"/empresa/calidad-y-seguridad/":{"on":true},"/privacidad/":{"on":true},"/legal/":{"on":true},"/soluciones/suministro-de-acpm/":{"on":true},"/soluciones/paneles-solares/":{"on":true},"/soluciones/almacenamiento-de-combustible/":{"on":true},"/soluciones/mantenimiento-industrial/":{"on":true},"/soluciones/microfiltracion/":{"on":true},"/soluciones/lubricantes/":{"on":true},"/soluciones/urea/":{"on":true},"/soluciones/suministros-industriales/":{"on":true},"/soluciones/control-de-calidad/":{"on":true},"/soluciones/formacion/":{"on":true}}}')
ON DUPLICATE KEY UPDATE id=id;
INSERT INTO cms_head(id,draft,published) VALUES(1,1,1) ON DUPLICATE KEY UPDATE id=id;
