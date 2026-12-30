CREATE TABLE IF NOT EXISTS clients (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, name VARCHAR(150) UNIQUE NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS projects (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, client_id BIGINT NOT NULL, name VARCHAR(150) NOT NULL,
 meter_from_id BIGINT NULL, meter_batch_id BIGINT NULL,
 UNIQUE(client_id,name), FOREIGN KEY(client_id) REFERENCES clients(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS grants_project (
 user_id BIGINT NOT NULL, project_id BIGINT NOT NULL, can_export BOOLEAN NOT NULL DEFAULT FALSE,
 PRIMARY KEY(user_id,project_id), FOREIGN KEY(user_id) REFERENCES users(id), FOREIGN KEY(project_id) REFERENCES projects(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS batches (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, project_id BIGINT NOT NULL, file_hash CHAR(64) NOT NULL,
 status ENUM('draft','published','archived') NOT NULL DEFAULT 'draft', created_by BIGINT NULL,
 row_count INT NOT NULL DEFAULT 0, volume DECIMAL(18,3) NOT NULL DEFAULT 0,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, UNIQUE(project_id,file_hash), UNIQUE(id,project_id),
 FOREIGN KEY(project_id) REFERENCES projects(id), FOREIGN KEY(created_by) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS deliveries (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, project_id BIGINT NOT NULL, batch_id BIGINT NOT NULL,
 source_ref VARCHAR(160) NOT NULL, delivered_on DATE NOT NULL, delivered_time TIME NOT NULL,
 front VARCHAR(160), destination VARCHAR(160) NOT NULL, gallons DECIMAL(18,3) NOT NULL,
 remision VARCHAR(64) NOT NULL, ticket VARCHAR(64), odometer VARCHAR(64) NULL, receipt VARCHAR(64) NOT NULL,
 UNIQUE(batch_id,source_ref), INDEX(project_id,delivered_on,remision), INDEX(project_id,ticket),
 FOREIGN KEY(batch_id,project_id) REFERENCES batches(id,project_id),
 CHECK(receipt=remision), CHECK(gallons>0), CHECK(CHAR_LENGTH(TRIM(remision))>0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS client_modules (
 client_id BIGINT NOT NULL, module_key VARCHAR(48) NOT NULL, enabled BOOLEAN NOT NULL DEFAULT FALSE,
 PRIMARY KEY(client_id,module_key), FOREIGN KEY(client_id) REFERENCES clients(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS project_documents (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, project_id BIGINT NOT NULL, category VARCHAR(48) NOT NULL,
 object_key VARCHAR(350) NOT NULL, checksum CHAR(64) NOT NULL, published BOOLEAN NOT NULL DEFAULT FALSE,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY(project_id) REFERENCES projects(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
