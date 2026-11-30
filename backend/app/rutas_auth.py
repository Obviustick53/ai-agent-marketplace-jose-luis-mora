"""Registro e inicio de sesión de cuentas del marketplace."""
from mysql.connector import IntegrityError
from flask import Blueprint, abort, current_app, jsonify, request

from . import confirmaciones, cuentas, validacion
from .db import auditar, consultar, ejecutar, transaccion
from .seguridad import (
    ROLES_NEGOCIO, cerrar_sesion, comprobar_limite, csrf_token, hash_password, iniciar_sesion,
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

    with transaccion():
        try:
            cuenta_id = ejecutar(
                """INSERT INTO cuentas (nombre, email, password_hash, rol, estado)
                   VALUES (%s, %s, %s, %s, 'pendiente')""",
                (nombre, email, password_hash, rol),
            )
        except IntegrityError as error:
            if error.errno != 1062:
                raise
        else:
            cuentas.preparar_perfil(cuenta_id, presentacion, referrer["cuenta_id"] if referrer else None)
            confirmaciones.enviar(cuenta_id, email)
            auditar("cuenta_registrada", cuenta_id, cuenta_id)
    return jsonify(mensaje="Si la solicitud requiere confirmación, recibirás un enlace en el correo indicado."), 202


@bp.post("/confirmar")
def confirmar():
    limitar("confirmar-correo", request.remote_addr or "local", 20)
    datos = validacion.objeto()
    password = datos.get("password")
    if not isinstance(password, str) or not 1 <= len(password) <= 128:
        abort(422, description="Indica la contraseña del registro.")
    confirmaciones.confirmar(datos.get("token"), password)
    return jsonify(mensaje="Correo confirmado. Tu solicitud está lista para revisión.")


@bp.post("/confirmacion/reenviar")
def reenviar_confirmacion():
    limitar("reenviar-confirmacion", request.remote_addr or "local", 8)
    datos = validacion.objeto()
    email = validacion.correo(datos.get("email"))
    password = datos.get("password")
    if not isinstance(password, str) or not 1 <= len(password) <= 128:
        abort(422, description="Indique el correo y la contraseña del registro.")
    cuenta = consultar("SELECT id, password_hash FROM cuentas WHERE email = %s", (email,), uno=True)
    coincide = password_valida(cuenta["password_hash"] if cuenta else None, password)
    if coincide:
        with transaccion():
            pendiente = consultar(
                """SELECT c.id FROM cuentas c JOIN perfiles_marketplace p ON p.cuenta_id = c.id
                   WHERE c.id = %s AND c.estado = 'pendiente' AND p.correo_confirmado_en IS NULL
                   FOR UPDATE""",
                (cuenta["id"],), uno=True,
            )
            if pendiente:
                confirmaciones.enviar(pendiente["id"], email)
    return jsonify(mensaje="Si la solicitud admite un nuevo enlace, lo recibirás por correo."), 202


@bp.post("/ingresar")
def ingresar():
    origen = request.remote_addr or "local"
    limitar("ingreso-ip", origen, 30)
    datos = validacion.objeto()
    email = validacion.correo(datos.get("email"))
    par = f"{origen}\0{email}"
    comprobar_limite("ingreso-invalido", par, 8)
    password = datos.get("password")
    coincide = False
    if isinstance(password, str) and 1 <= len(password) <= 128:
        cuenta = consultar(
            "SELECT id, password_hash, estado FROM cuentas WHERE email = %s",
            (email,), uno=True,
        )
        coincide = password_valida(cuenta["password_hash"] if cuenta else None, password)
    if not coincide:
        limitar("ingreso-invalido", par, 8)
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


@bp.route("/clave", methods=["POST", "DELETE"])
@rol_requerido(*ROLES_NEGOCIO)
def cambiar_clave():
    cuenta_id = usuario_actual()["id"]
    limitar("rotacion-clave", str(cuenta_id), 4)
    password = validacion.objeto().get("password")
    if not isinstance(password, str) or not 1 <= len(password) <= 128:
        abort(422, description="Confirma la contraseña de la cuenta.")
    if request.method == "DELETE":
        cuentas.cambiar_clave(cuenta_id, password, revocar=True)
        return jsonify(mensaje="Clave revocada.")
    clave = cuentas.cambiar_clave(cuenta_id, password)
    return jsonify(clave=clave, mensaje="Copia la clave. Solo se muestra al emitirla.")
