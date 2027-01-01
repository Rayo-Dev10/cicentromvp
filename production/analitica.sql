-- Datos agregados por día de Colombia y variante pública de contenido.
-- La migración puede repetirse sin activar la captura ni cambiar el ajuste actual.
CREATE TABLE IF NOT EXISTS web_metrics (
    day_co DATE NOT NULL,
    route VARCHAR(180) NOT NULL,
    layout_id CHAR(12) NOT NULL,
    viewport CHAR(1) NOT NULL,
    zone_key VARCHAR(48) NOT NULL,
    views BIGINT UNSIGNED NOT NULL DEFAULT 0,
    actions BIGINT UNSIGNED NOT NULL DEFAULT 0,
    mouse_hits BIGINT UNSIGNED NOT NULL DEFAULT 0,
    touches BIGINT UNSIGNED NOT NULL DEFAULT 0,
    keyboard_hits BIGINT UNSIGNED NOT NULL DEFAULT 0,
    repeat_groups BIGINT UNSIGNED NOT NULL DEFAULT 0,
    active_seconds BIGINT UNSIGNED NOT NULL DEFAULT 0,
    s25 BIGINT UNSIGNED NOT NULL DEFAULT 0,
    s50 BIGINT UNSIGNED NOT NULL DEFAULT 0,
    s75 BIGINT UNSIGNED NOT NULL DEFAULT 0,
    s90 BIGINT UNSIGNED NOT NULL DEFAULT 0,
    s100 BIGINT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY(route,layout_id,viewport,day_co,zone_key),
    INDEX(day_co,zone_key)
) ENGINE=InnoDB DEFAULT CHARSET=ascii COLLATE=ascii_bin;
CREATE TABLE IF NOT EXISTS web_heat (
    day_co DATE NOT NULL,
    route VARCHAR(180) NOT NULL,
    layout_id CHAR(12) NOT NULL,
    viewport CHAR(1) NOT NULL,
    zone_key VARCHAR(48) NOT NULL,
    cell_no SMALLINT UNSIGNED NOT NULL,
    hits BIGINT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY(route,layout_id,viewport,zone_key,day_co,cell_no),
    INDEX(day_co)
) ENGINE=InnoDB DEFAULT CHARSET=ascii COLLATE=ascii_bin;
CREATE TABLE IF NOT EXISTS web_measurement (
    id TINYINT PRIMARY KEY,
    enabled BOOLEAN NOT NULL DEFAULT FALSE,
    reader_hash CHAR(64) NULL,
    approved_notice VARCHAR(16) NULL,
    revision INT UNSIGNED NOT NULL DEFAULT 0,
    changed TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=ascii;
INSERT IGNORE INTO web_measurement (id) VALUES (1);
