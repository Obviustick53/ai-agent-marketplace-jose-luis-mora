"""Registro e inicio de sesión de cuentas del marketplace."""
from mysql.connector import IntegrityError
from flask import Blueprint, abort, current_app, jsonify, request

from . import correo, cuentas, validacion
from .db import auditar, consultar, ejecutar, transaccion
from .seguridad import (
    ROLES_NEGOCIO, cerrar_sesion, csrf_token, hash_password, iniciar_sesion,
    limitar, password_valida, rol_requerido, usuario_actual,
)

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@bp.post("/registro")
def registro():
    limitar("registro", request.remote_addr or "local", 12)
    datos = validacion.objeto()
    nombre = validacion.texto(datos.get("nombre"), "El nombre", 120, 2)
    email = validacion.correo(datos.get("email"))
    presentacion = validacion.texto(datos.get("presentacion", ""), "La presentación", 500, 0)
    codigo = validacion.texto(datos.get("referido", ""), "El código de referido", 16, 0).upper()
    password = datos.get("password")
    if not isinstance(password, str) or not 12 <= len(password) <= 128:
        abort(422, description="La contraseña debe tener entre 12 y 128 caracteres.")
    rol = datos.get("rol")
    if not isinstance(rol, str) or not current_app.config["CASO"]["roles"].get(rol, {}).get("registro_publico"):
        abort(422, description="Seleccione un tipo de cuenta de registro público.")
    try:
        password_hash = hash_password(password)
    except UnicodeError:
        abort(422, description="La contraseña contiene caracteres inválidos.")

    referrer = None
    if codigo:
        referrer = consultar(
            """SELECT p.cuenta_id FROM perfiles_marketplace p JOIN cuentas c ON c.id = p.cuenta_id
               WHERE p.codigo_referido = %s AND c.estado = 'activo'""",
            (codigo,), uno=True,
        )
        if referrer is None:
            abort(422, description="El código de referido no es válido.")

    try:
        with transaccion():
            cuenta_id = ejecutar(
                """INSERT INTO cuentas (nombre, email, password_hash, rol, estado)
                   VALUES (%s, %s, %s, %s, 'pendiente')""",
                (nombre, email, password_hash, rol),
            )
            cuentas.preparar_perfil(cuenta_id, presentacion, referrer["cuenta_id"] if referrer else None)
            correo.encolar(
                cuenta_id, "registro", email, "Solicitud de registro recibida",
                "Tu cuenta quedó pendiente de aprobación. Recibirás un correo cuando se revise.",
            )
            auditar("cuenta_registrada", cuenta_id, cuenta_id)
    except IntegrityError as error:
        if error.errno == 1062:
            abort(409, description="El correo ya tiene una cuenta registrada.")
        raise
    return jsonify(mensaje="Solicitud registrada. Te avisaremos por correo cuando sea revisada."), 201


@bp.post("/ingresar")
def ingresar():
    limitar("ingreso-ip", request.remote_addr or "local", 30)
    datos = validacion.objeto()
    email = validacion.correo(datos.get("email"))
    limitar("ingreso-cuenta", email, 8)
    password = datos.get("password")
    if not isinstance(password, str) or not 1 <= len(password) <= 128:
        abort(401, description="Correo o contraseña incorrectos.")
    cuenta = consultar(
        "SELECT id, password_hash, estado FROM cuentas WHERE email = %s",
        (email,), uno=True,
    )
    try:
        coincide = password_valida(cuenta["password_hash"] if cuenta else None, password)
    except (ValueError, UnicodeError):
        coincide = False
    if not coincide:
        abort(401, description="Correo o contraseña incorrectos.")
    if cuenta["estado"] != "activo":
        aborto = "Tu cuenta está pendiente de aprobación." if cuenta["estado"] == "pendiente" else "Tu cuenta no está activa."
        abort(403, description=aborto)
    with transaccion():
        iniciar_sesion(cuenta["id"])
    return jsonify(usuario=usuario_actual(), csrf_token=csrf_token())


@bp.post("/salir")
def salir():
    cerrar_sesion()
    return jsonify(usuario=None, csrf_token=csrf_token())


@bp.get("/yo")
def yo():
    return jsonify(usuario=usuario_actual(), csrf_token=csrf_token())


@bp.post("/clave")
@rol_requerido(*ROLES_NEGOCIO)
def nueva_clave():
    cuenta_id = usuario_actual()["id"]
    limitar("rotacion-clave", str(cuenta_id), 4)
    cuentas.rotar_clave(cuenta_id)
    return jsonify(mensaje="Se emitió una nueva clave. Revisa Mailpit.")
