"""Publicación y visibilidad de agentes."""
import re

from flask import abort
from mysql.connector import IntegrityError

from . import api_externa, validacion
from .db import auditar, consultar, ejecutar, transaccion

CAMPOS = """a.id, a.autor_id, c.nombre AS autor, a.nombre, a.descripcion, a.categoria,
            a.modelo, a.slug_prueba, a.precio_centavos, a.estado, a.creado_en"""
PATRON_SLUG = re.compile(r"[a-z0-9](?:[a-z0-9-]{1,58}[a-z0-9])")


def ficha(fila):
    return {**fila, "endpoint_prueba": f"/api/v1/prueba/{fila['slug_prueba']}"}


def publicados(termino: str, cursor: int):
    literal = termino.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    filtro = f"%{literal}%"
    filas = consultar(
        f"""SELECT {CAMPOS} FROM agentes a JOIN cuentas c ON c.id = a.autor_id
            WHERE a.estado = 'aprobado' AND c.estado = 'activo' AND a.id < %s
              AND (a.nombre LIKE %s ESCAPE '!' OR a.categoria LIKE %s ESCAPE '!'
                   OR a.descripcion LIKE %s ESCAPE '!')
            ORDER BY a.id DESC LIMIT 51""",
        (cursor, filtro, filtro, filtro),
    )
    return [ficha(fila) for fila in filas]


def publicado(agente_id: int | None = None, slug: str | None = None):
    fila = consultar(
        f"""SELECT {CAMPOS} FROM agentes a JOIN cuentas c ON c.id = a.autor_id
            WHERE a.estado = 'aprobado' AND c.estado = 'activo' AND (a.id = %s OR a.slug_prueba = %s)""",
        (agente_id, slug), uno=True,
    )
    return ficha(fila) if fila else None


def del_autor(autor_id: int):
    filas = consultar(
        f"""SELECT {CAMPOS} FROM agentes a JOIN cuentas c ON c.id = a.autor_id
            WHERE a.autor_id = %s ORDER BY a.id DESC""",
        (autor_id,),
    )
    return [ficha(fila) for fila in filas]


def publicar(autor_id: int, datos: dict) -> int:
    nombre = validacion.texto(datos.get("nombre"), "El nombre", 120, 2)
    descripcion = validacion.texto(datos.get("descripcion"), "La descripción", 1200, 5)
    categoria = validacion.texto(datos.get("categoria"), "La categoría", 60, 2)
    modelo = validacion.texto(datos.get("modelo"), "El modelo", 150)
    slug = validacion.texto(datos.get("slug_prueba"), "La ruta de prueba", 60, 3)
    precio = validacion.entero(datos.get("precio_centavos"), "El precio en centavos", 0, validacion.MONTO_MAXIMO)
    if not PATRON_SLUG.fullmatch(slug):
        abort(422, description="Use letras minúsculas, números y guiones para la ruta de prueba.")
    if modelo not in {item["id"] for item in api_externa.modelos()}:
        abort(422, description="Seleccione un modelo disponible del proveedor.")
    try:
        with transaccion():
            agente_id = ejecutar(
                """INSERT INTO agentes (autor_id, nombre, descripcion, categoria, modelo, slug_prueba, precio_centavos)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (autor_id, nombre, descripcion, categoria, modelo, slug, precio),
            )
            auditar("agente_publicado", agente_id, autor_id)
    except IntegrityError as error:
        if error.errno == 1062:
            abort(409, description="La ruta de prueba ya está en uso. Elija otra.")
        raise
    return agente_id


def solicitudes():
    filas = consultar(
        f"""SELECT {CAMPOS} FROM agentes a JOIN cuentas c ON c.id = a.autor_id
            WHERE a.estado = 'pendiente' ORDER BY a.id LIMIT 100"""
    )
    return [ficha(fila) for fila in filas]


def decidir(agente_id: int, aceptar: bool, admin_id: int):
    with transaccion():
        agente = consultar("SELECT estado FROM agentes WHERE id = %s FOR UPDATE", (agente_id,), uno=True)
        if agente is None:
            abort(404, description="El agente no existe.")
        if agente["estado"] != "pendiente":
            abort(409, description="Esta publicación ya fue revisada.")
        estado = "aprobado" if aceptar else "rechazado"
        ejecutar("UPDATE agentes SET estado = %s WHERE id = %s", (estado, agente_id))
        auditar(f"agente_{estado}", agente_id, admin_id)
        return estado
