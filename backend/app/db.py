"""Conexión por petición, consultas parametrizadas y transacciones explícitas."""
from contextlib import contextmanager
from datetime import datetime, timezone

import mysql.connector
from flask import current_app, g


def ahora_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def conexion():
    if "db" not in g:
        g.db = mysql.connector.connect(**current_app.config["DB"], autocommit=True)
    return g.db


def cerrar(_excepcion=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@contextmanager
def transaccion():
    db = conexion()
    db.start_transaction(isolation_level="READ COMMITTED")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def consultar(sql: str, parametros: tuple = (), uno: bool = False):
    with conexion().cursor(dictionary=True, buffered=True) as cursor:
        cursor.execute(sql, parametros)
        return cursor.fetchone() if uno else cursor.fetchall()


def ejecutar(sql: str, parametros: tuple = ()):
    with conexion().cursor() as cursor:
        cursor.execute(sql, parametros)
        return cursor.lastrowid


def actualizar(sql: str, parametros: tuple = ()) -> int:
    with conexion().cursor() as cursor:
        cursor.execute(sql, parametros)
        return cursor.rowcount


def auditar(accion: str, recurso_id: int, actor_id: int | None = None):
    ejecutar(
        "INSERT INTO eventos (actor_id, accion, recurso_id) VALUES (%s, %s, %s)",
        (actor_id, accion, recurso_id),
    )
