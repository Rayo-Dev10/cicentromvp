CREATE TABLE IF NOT EXISTS lead_management (
    reference CHAR(19) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
    responsible VARCHAR(100) NOT NULL DEFAULT '',
    due_on DATE NULL,
    INDEX leads_followup (due_on),
    FOREIGN KEY (reference) REFERENCES leads(reference) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
