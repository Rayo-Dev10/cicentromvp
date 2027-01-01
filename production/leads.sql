CREATE TABLE IF NOT EXISTS leads (
    reference CHAR(19) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
    token CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL UNIQUE,
    payload TEXT NOT NULL,
    stage VARCHAR(24) NOT NULL DEFAULT 'recibida',
    revision INT UNSIGNED NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    next_notice DATETIME NULL,
    attempts INT UNSIGNED NOT NULL DEFAULT 0,
    notified_at DATETIME NULL,
    INDEX leads_queue (next_notice),
    INDEX leads_newest (created_at, reference),
    INDEX leads_by_stage (stage, created_at, reference)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS lead_management (
    reference CHAR(19) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
    responsible VARCHAR(100) NOT NULL DEFAULT '',
    due_on DATE NULL,
    INDEX leads_followup (due_on),
    FOREIGN KEY (reference) REFERENCES leads(reference) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
