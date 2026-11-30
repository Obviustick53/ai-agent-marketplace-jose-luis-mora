"""Salud, configuración pública y perfil de la cuenta autenticada."""
from flask import Blueprint, current_app, jsonify

from . import validacion
from .db import consultar, ejecutar
from .seguridad import login_requerido, usuario_actual

bp = Blueprint("general", __name__, url_prefix="/api")


@bp.get("/salud")
def salud():
    consultar("SELECT id FROM cuentas LIMIT 1")
    return jsonify(estado="ok")


@bp.get("/config")
def config_publica():
    caso = current_app.config["CASO"]
    return jsonify(
        caso="marketplace", nombre=caso["nombre"], roles=caso["roles"],
    )


@bp.get("/perfil")
@login_requerido
def perfil():
    usuario = usuario_actual()
    datos = consultar(
        """SELECT presentacion, codigo_referido, clave_api_vence_en,
                  clave_api_hash IS NOT NULL AND clave_api_vence_en > UTC_TIMESTAMP(6) AS clave_activa
           FROM perfiles_marketplace WHERE cuenta_id = %s""",
        (usuario["id"],), uno=True,
    ) or {"presentacion": "", "codigo_referido": None, "clave_activa": False}
    return jsonify(cuenta={**usuario, **datos})


@bp.put("/perfil")
@login_requerido
def actualizar_perfil():
    datos = validacion.objeto()
    nombre = validacion.texto(datos.get("nombre"), "El nombre", 120, 2)
    cuenta = usuario_actual()
    ejecutar("UPDATE cuentas SET nombre = %s WHERE id = %s", (nombre, cuenta["id"]))
    return jsonify(usuario={**cuenta, "nombre": nombre})
