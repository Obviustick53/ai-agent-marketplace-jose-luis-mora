"""Aprovisionamiento MySQL ejecutado durante la instalación."""
import os

from flask import current_app

from .config import secreto
from .db import consultar, ejecutar

USUARIO_OPERACION = "marketplace_operacion"
PERMISOS = {
    "cuentas": "SELECT, INSERT, UPDATE",
    "perfiles_marketplace": "SELECT, INSERT, UPDATE",
    "confirmaciones_correo": "SELECT, INSERT, DELETE",
    "sesiones_web": "SELECT, INSERT, DELETE",
    "limites_peticion": "SELECT, INSERT, UPDATE, DELETE",
    "monederos": "SELECT, INSERT, UPDATE",
    "transferencias": "SELECT, INSERT",
    "movimientos": "SELECT, INSERT",
    "agentes": "SELECT, INSERT, UPDATE",
    "programaciones": "SELECT, INSERT, UPDATE",
    "ejecuciones": "SELECT, INSERT, UPDATE",
    "correos_pendientes": "SELECT, INSERT, UPDATE, DELETE",
    "eventos": "SELECT, INSERT",
    # MySQL exige un privilegio de escritura para SELECT ... FOR UPDATE.
    "cupos": "SELECT, UPDATE",
}


def aprovisionar():
    password = secreto("MYSQL_APP_PASSWORD", 32)
    anterior = os.environ.get("MYSQL_USUARIO_ANTERIOR", "marketplace")
    if anterior in {"root", USUARIO_OPERACION}:
        raise ValueError("MYSQL_USER identifica únicamente la cuenta anterior del Marketplace.")
    esquema = current_app.config["DB"]["database"].replace("`", "``")
    ejecutar("CREATE USER IF NOT EXISTS %s@'%' IDENTIFIED BY %s ACCOUNT LOCK", (USUARIO_OPERACION, password))
    ejecutar("ALTER USER %s@'%' IDENTIFIED BY %s ACCOUNT LOCK", (USUARIO_OPERACION, password))
    ejecutar("REVOKE ALL PRIVILEGES, GRANT OPTION FROM %s@'%'", (USUARIO_OPERACION,))
    for tabla, privilegios in PERMISOS.items():
        ejecutar(f"GRANT {privilegios} ON `{esquema}`.`{tabla}` TO %s@'%'", (USUARIO_OPERACION,))
    ejecutar("ALTER USER %s@'%' ACCOUNT UNLOCK", (USUARIO_OPERACION,))

    existe_anterior = consultar("SELECT 1 FROM mysql.user WHERE User = %s AND Host = '%'", (anterior,), uno=True)
    if existe_anterior:
        ejecutar("ALTER USER %s@'%' ACCOUNT LOCK", (anterior,))
    if consultar("SELECT 1 FROM mysql.user WHERE User = 'root' AND Host = '%'", uno=True):
        ejecutar("ALTER USER 'root'@'%' ACCOUNT LOCK")
