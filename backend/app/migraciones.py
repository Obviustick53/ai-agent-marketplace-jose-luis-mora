"""Cambios de esquema reanudables para las instalaciones existentes."""
from flask import current_app

from .db import consultar, ejecutar


def columna(tabla: str, nombre: str):
    return consultar(
        """SELECT IS_NULLABLE AS admite_nulos, COLUMN_TYPE AS tipo FROM information_schema.COLUMNS
           WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND COLUMN_NAME = %s""",
        (tabla, nombre), uno=True,
    )


def agregar_indice(tabla: str, nombre: str, columnas: str):
    existe = consultar(
        """SELECT 1 FROM information_schema.STATISTICS
           WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND INDEX_NAME = %s LIMIT 1""",
        (tabla, nombre), uno=True,
    )
    if not existe:
        ejecutar(f"ALTER TABLE {tabla} ADD INDEX {nombre} ({columnas})")


def aplicar():
    vence_en = columna("ejecuciones", "vence_en")
    if vence_en is None:
        ejecutar("ALTER TABLE ejecuciones ADD COLUMN vence_en DATETIME(6) NULL")
    if vence_en is None or vence_en["admite_nulos"] == "YES":
        ejecutar(
            """UPDATE ejecuciones SET vence_en = solicitada_en + INTERVAL %s SECOND
               WHERE vence_en IS NULL""",
            (current_app.config["COLA_VIGENCIA_SEGUNDOS"],),
        )
        ejecutar("ALTER TABLE ejecuciones MODIFY vence_en DATETIME(6) NOT NULL")
    agregar_indice("ejecuciones", "ix_ejecuciones_vence", "estado, vence_en")
    agregar_indice("ejecuciones", "ix_ejecuciones_pendientes", "estado, cuenta_id")
    agregar_indice("programaciones", "ix_programaciones_cupo", "activa, cuenta_id")
    if columna("perfiles_marketplace", "correo_confirmado_en") is None:
        ejecutar("ALTER TABLE perfiles_marketplace ADD COLUMN correo_confirmado_en DATETIME(6) NULL")
    if columna("perfiles_marketplace", "clave_api_vence_en") is None:
        ejecutar("ALTER TABLE perfiles_marketplace ADD COLUMN clave_api_vence_en DATETIME(6) NULL")
    ejecutar(
        """UPDATE perfiles_marketplace SET clave_api_hash = NULL
           WHERE clave_api_hash IS NOT NULL AND clave_api_vence_en IS NULL"""
    )
    if "'aprobacion'" not in columna("correos_pendientes", "tipo")["tipo"]:
        ejecutar("DELETE FROM correos_pendientes WHERE tipo = 'clave'")
        ejecutar("ALTER TABLE correos_pendientes MODIFY tipo ENUM('registro','aprobacion','rechazo') NOT NULL")
