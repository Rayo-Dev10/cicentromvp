-- Respuesta opcional. landing es la página pública inmediatamente anterior, nunca una búsqueda.
CREATE TABLE IF NOT EXISTS lead_attribution (
    reference CHAR(19) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
    source VARCHAR(24) NOT NULL,
    landing VARCHAR(180) NULL,
    notice_version VARCHAR(24) NOT NULL,
    created_at DATETIME NOT NULL,
    INDEX leads_channel_date (created_at, source),
    FOREIGN KEY (reference) REFERENCES leads(reference) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=ascii COLLATE=ascii_bin;
