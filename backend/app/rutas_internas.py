"""Interfaz privada de los robots de aprobación, despacho, ejecución y correo."""
import hmac
import time

from flask import Blueprint, abort, current_app, jsonify, request

from . import correo, cuentas, ejecuciones, programaciones
from .db import ejecutar

bp = Blueprint("interno", __name__, url_prefix="/api/internal")


@bp.before_request
def verificar_token():
    recibido = request.headers.get("X-Internal-Token", "").encode()
    esperado = current_app.config["WORKER_TOKEN"].encode()
    if not hmac.compare_digest(recibido, esperado):
        abort(401)


@bp.post("/aprobaciones")
def aprobar():
    fecha_minima = int(time.time()) // 60 - 5
    ejecutar("DELETE FROM limites_peticion WHERE ventana < %s LIMIT 1000", (fecha_minima,))
    ejecutar("DELETE FROM sesiones_web WHERE vence_en <= UTC_TIMESTAMP(6) LIMIT 1000")
    return jsonify(aprobadas=cuentas.aprobar_completas())


@bp.post("/programaciones/despachar")
def despachar():
    return jsonify(encoladas=programaciones.despachar())


@bp.post("/ejecuciones/procesar")
def procesar():
    return jsonify(procesada=ejecuciones.procesar())


@bp.post("/correos/despachar")
def correos():
    return jsonify(enviado=correo.despachar_correo())
