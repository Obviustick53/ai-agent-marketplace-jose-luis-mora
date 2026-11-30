-- Montos en centavos de USD. Las tablas de negocio usan transacciones de InnoDB.
CREATE TABLE IF NOT EXISTS perfiles_marketplace (
    cuenta_id BIGINT UNSIGNED PRIMARY KEY,
    presentacion VARCHAR(500) NOT NULL DEFAULT '',
    codigo_referido CHAR(16) CHARACTER SET ascii COLLATE ascii_bin UNIQUE,
    referido_por BIGINT UNSIGNED,
    clave_api_hash BINARY(32) UNIQUE,
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id),
    FOREIGN KEY (referido_por) REFERENCES cuentas(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS sesiones_web (
    huella BINARY(32) PRIMARY KEY,
    cuenta_id BIGINT UNSIGNED NOT NULL,
    vence_en DATETIME(6) NOT NULL,
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id),
    INDEX ix_sesiones_vence (vence_en)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS confirmaciones_correo (
    cuenta_id BIGINT UNSIGNED PRIMARY KEY,
    huella BINARY(32) NOT NULL UNIQUE,
    vence_en DATETIME(6) NOT NULL,
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS limites_peticion (
    huella BINARY(32) NOT NULL,
    ventana BIGINT UNSIGNED NOT NULL,
    intentos INT UNSIGNED NOT NULL,
    PRIMARY KEY (huella, ventana),
    INDEX ix_limites_ventana (ventana)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS monederos (
    cuenta_id BIGINT UNSIGNED PRIMARY KEY,
    saldo_centavos BIGINT NOT NULL DEFAULT 0 CHECK (saldo_centavos BETWEEN 0 AND 1000000000000),
    reservado_centavos BIGINT NOT NULL DEFAULT 0,
    CHECK (reservado_centavos BETWEEN 0 AND saldo_centavos),
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS transferencias (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    emisor_id BIGINT UNSIGNED NOT NULL,
    receptor_id BIGINT UNSIGNED NOT NULL,
    monto_centavos BIGINT NOT NULL CHECK (monto_centavos > 0),
    identificador VARCHAR(96) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    creada_en DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT uq_transferencia UNIQUE (emisor_id, identificador),
    CONSTRAINT ck_receptor_distinto CHECK (emisor_id <> receptor_id),
    FOREIGN KEY (emisor_id) REFERENCES cuentas(id),
    FOREIGN KEY (receptor_id) REFERENCES cuentas(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS movimientos (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    cuenta_id BIGINT UNSIGNED NOT NULL,
    monto_centavos BIGINT NOT NULL,
    tipo ENUM('saldo_inicial','referido','cargo','envio','recepcion') NOT NULL,
    referencia BIGINT UNSIGNED NOT NULL,
    creado_en DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT uq_movimiento UNIQUE (cuenta_id, tipo, referencia),
    INDEX ix_movimientos_cuenta (cuenta_id, id),
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS agentes (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    autor_id BIGINT UNSIGNED NOT NULL,
    nombre VARCHAR(120) NOT NULL,
    descripcion VARCHAR(1200) NOT NULL,
    categoria VARCHAR(60) NOT NULL,
    modelo VARCHAR(150) NOT NULL,
    slug_prueba VARCHAR(60) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    precio_centavos BIGINT NOT NULL CHECK (precio_centavos >= 0),
    estado ENUM('pendiente','aprobado','rechazado') NOT NULL DEFAULT 'pendiente',
    creado_en DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT uq_agente_slug UNIQUE (slug_prueba),
    INDEX ix_agentes_estado (estado, id),
    INDEX ix_agentes_autor (autor_id, id),
    FOREIGN KEY (autor_id) REFERENCES cuentas(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS programaciones (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    cuenta_id BIGINT UNSIGNED NOT NULL,
    agente_id BIGINT UNSIGNED NOT NULL,
    tipo ENUM('recurrente','condicional') NOT NULL,
    prompt VARCHAR(2000) NOT NULL,
    intervalo_segundos INT UNSIGNED,
    umbral_centavos BIGINT,
    identificador VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    activa BOOLEAN NOT NULL DEFAULT TRUE,
    armada BOOLEAN NOT NULL DEFAULT TRUE,
    proxima_en DATETIME(6) NOT NULL,
    ultimo_estado VARCHAR(40) NOT NULL DEFAULT 'programada',
    creada_en DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT uq_programacion UNIQUE (cuenta_id, identificador),
    INDEX ix_programaciones_activas (activa, proxima_en, id),
    INDEX ix_programaciones_cuenta (cuenta_id, id),
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id),
    FOREIGN KEY (agente_id) REFERENCES agentes(id),
    CHECK ((tipo = 'recurrente' AND intervalo_segundos IS NOT NULL AND intervalo_segundos BETWEEN 5 AND 604800 AND umbral_centavos IS NULL)
        OR (tipo = 'condicional' AND intervalo_segundos IS NULL AND umbral_centavos IS NOT NULL AND umbral_centavos >= 0))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ejecuciones (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    cuenta_id BIGINT UNSIGNED NOT NULL,
    agente_id BIGINT UNSIGNED NOT NULL,
    programacion_id BIGINT UNSIGNED,
    origen ENUM('api','recurrente','condicional') NOT NULL,
    estado ENUM('en_cola','ejecutando','completada','fallida') NOT NULL DEFAULT 'en_cola',
    identificador VARCHAR(96) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    huella_solicitud BINARY(32) NOT NULL,
    modelo VARCHAR(150) NOT NULL,
    prompt VARCHAR(2000),
    costo_centavos BIGINT NOT NULL CHECK (costo_centavos >= 0),
    resultado VARCHAR(1200),
    solicitada_en DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    reclamada_en DATETIME(6),
    terminada_en DATETIME(6),
    CONSTRAINT uq_ejecucion UNIQUE (cuenta_id, identificador),
    INDEX ix_ejecuciones_cuenta (cuenta_id, id),
    INDEX ix_ejecuciones_estado (estado, id),
    INDEX ix_ejecuciones_reclamadas (estado, reclamada_en),
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id),
    FOREIGN KEY (agente_id) REFERENCES agentes(id),
    FOREIGN KEY (programacion_id) REFERENCES programaciones(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS correos_pendientes (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    cuenta_id BIGINT UNSIGNED NOT NULL,
    tipo ENUM('registro','aprobacion','rechazo') NOT NULL,
    cifrado VARBINARY(4096) NOT NULL,
    reintentar_en DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    INDEX ix_correo_reintentar (reintentar_en, id),
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS eventos (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    actor_id BIGINT UNSIGNED,
    accion VARCHAR(50) NOT NULL,
    recurso_id BIGINT UNSIGNED NOT NULL,
    creado_en DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    FOREIGN KEY (actor_id) REFERENCES cuentas(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS cupos (
    tipo ENUM('ejecuciones','programaciones') PRIMARY KEY
) ENGINE=InnoDB;

INSERT IGNORE INTO cupos (tipo) VALUES ('ejecuciones'), ('programaciones');
