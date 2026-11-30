"""Revisión de solicitudes por el rol administrador."""
from flask import Blueprint, abort, jsonify

from . import catalogo, cuentas, validacion
from .db import consultar
from .seguridad import rol_requerido, usuario_actual

bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def decision() -> bool:
    aceptar = validacion.objeto().get("aceptar")
    if type(aceptar) is not bool:
        abort(422, description="Indique si se aprueba o rechaza la solicitud.")
    return aceptar


@bp.get("/cuentas")
@rol_requerido("admin")
def solicitudes_cuentas():
    filas = consultar(
        """SELECT c.id, c.nombre, c.email, c.rol, c.creado_en, p.presentacion,
                  p.correo_confirmado_en IS NOT NULL AS correo_confirmado
           FROM cuentas c JOIN perfiles_marketplace p ON p.cuenta_id = c.id
           WHERE c.estado = 'pendiente' ORDER BY c.id LIMIT 100"""
    )
    return jsonify(cuentas=filas)


@bp.post("/cuentas/<int:cuenta_id>/decision")
@rol_requerido("admin")
def decidir_cuenta(cuenta_id):
    aceptar = decision()
    if not cuentas.decidir(cuenta_id, aceptar, usuario_actual()["id"]):
        abort(409, description="Esta cuenta ya fue revisada. Actualice las solicitudes.")
    return jsonify(estado="activo" if aceptar else "rechazado")


@bp.get("/agentes")
@rol_requerido("admin")
def solicitudes_agentes():
    return jsonify(agentes=catalogo.solicitudes())


@bp.post("/agentes/<int:agente_id>/decision")
@rol_requerido("admin")
def decidir_agente(agente_id):
    estado = catalogo.decidir(agente_id, decision(), usuario_actual()["id"])
    return jsonify(estado=estado)


@bp.get("/eventos")
@rol_requerido("admin")
def eventos():
    return jsonify(eventos=consultar(
        """SELECT e.id, c.nombre AS actor, e.accion, e.recurso_id, e.creado_en
           FROM eventos e LEFT JOIN cuentas c ON c.id = e.actor_id ORDER BY e.id DESC LIMIT 30"""
    ))
