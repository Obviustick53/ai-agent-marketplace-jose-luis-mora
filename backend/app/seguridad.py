"""Sesiones revocables, permisos, CSRF y autenticación de la API."""
from functools import wraps
import hashlib
import hmac
import re
import secrets
import time

from flask import abort, current_app, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from .db import consultar, ejecutar, transaccion

ROLES_NEGOCIO = ("empresa", "desarrollador")
PATRON_CLAVE = re.compile(r"mkt_[A-Za-z0-9_-]{43}")
HASH_REFERENCIA = generate_password_hash(secrets.token_urlsafe(24), method="scrypt")


def huella(texto: str) -> bytes:
    return hashlib.sha256(texto.encode("utf-8")).digest()


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="scrypt")


def password_valida(guardado: str | None, password: str) -> bool:
    # Hacemos el mismo trabajo para cuentas inexistentes y hashes antiguos de la plantilla.
    valor = guardado if guardado and guardado.startswith("scrypt:") else HASH_REFERENCIA
    try:
        coincide = check_password_hash(valor, password)
    except (ValueError, UnicodeError):
        return False
    return bool(guardado and valor == guardado and coincide)


def usuario_actual():
    if "usuario" not in g:
        sid = session.get("sid")
        g.usuario = consultar(
            """SELECT c.id, c.nombre, c.email, c.rol
               FROM sesiones_web s JOIN cuentas c ON c.id = s.cuenta_id
               WHERE s.huella = %s AND s.vence_en > UTC_TIMESTAMP(6) AND c.estado = 'activo'""",
            (huella(sid),), uno=True,
        ) if isinstance(sid, str) else None
    return g.usuario


def iniciar_sesion(cuenta_id: int):
    cerrar_sesion()
    sid = secrets.token_urlsafe(32)
    ejecutar(
        "INSERT INTO sesiones_web (huella, cuenta_id, vence_en) VALUES (%s, %s, UTC_TIMESTAMP(6) + INTERVAL 4 HOUR)",
        (huella(sid), cuenta_id),
    )
    session.permanent = True
    session["sid"] = sid
    g.pop("usuario", None)


def cerrar_sesion():
    sid = session.get("sid")
    if isinstance(sid, str):
        ejecutar("DELETE FROM sesiones_web WHERE huella = %s", (huella(sid),))
    session.clear()
    g.pop("usuario", None)


def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def verificar_csrf():
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return
    if request.blueprint in {"interno", "api_claves"}:
        return
    esperado = session.get("csrf", "").encode()
    recibido = request.headers.get("X-CSRF-Token", "").encode()
    if not esperado or not hmac.compare_digest(esperado, recibido):
        return jsonify(
            codigo="csrf_invalido",
            error="La sesión del formulario cambió. Comprueba tu cuenta y vuelve a enviar la solicitud.",
        ), 403


def rol_requerido(*roles):
    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            usuario = usuario_actual()
            if usuario is None:
                abort(401, description="Inicie sesión para continuar.")
            if roles and usuario["rol"] not in roles:
                abort(403, description="La cuenta no tiene permiso para esta acción.")
            return vista(*args, **kwargs)
        return envoltura
    return decorador


login_requerido = rol_requerido()


def clave_requerida(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        prefijo, _, clave = request.headers.get("Authorization", "").partition(" ")
        if prefijo.lower() != "bearer" or not PATRON_CLAVE.fullmatch(clave):
            abort(401, description="Se requiere una clave de API válida.")
        g.titular_clave = consultar(
            """SELECT c.id, c.rol FROM cuentas c JOIN perfiles_marketplace p ON p.cuenta_id = c.id
               WHERE p.clave_api_hash = %s AND p.clave_api_vence_en > UTC_TIMESTAMP(6)
                 AND c.estado = 'activo' AND c.rol IN ('empresa', 'desarrollador')""",
            (huella(clave),), uno=True,
        )
        if g.titular_clave is None:
            abort(401, description="Se requiere una clave de API válida.")
        return vista(*args, **kwargs)
    return envoltura


def identificador_limite(ambito: str, clave: str) -> tuple[bytes, int]:
    ventana = int(time.time()) // 60
    firma = hmac.digest(current_app.config["SECRET_KEY"].encode(), f"{ambito}:{clave}".encode(), "sha256")
    return firma, ventana


def _rechazar_por_cuota():
    abort(429, description="Se alcanzó el límite de solicitudes. Intente de nuevo en un minuto.")


def comprobar_limite(ambito: str, clave: str, maximo: int):
    fila = consultar(
        "SELECT intentos FROM limites_peticion WHERE huella = %s AND ventana = %s",
        identificador_limite(ambito, clave), uno=True,
    )
    if fila and fila["intentos"] >= maximo:
        _rechazar_por_cuota()


def limitar(ambito: str, clave: str, maximo: int):
    """Contabiliza la cuota en MySQL para compartirla entre procesos de Gunicorn."""
    firma, ventana = identificador_limite(ambito, clave)
    with transaccion():
        ejecutar(
            """INSERT INTO limites_peticion (huella, ventana, intentos) VALUES (%s, %s, 1)
               ON DUPLICATE KEY UPDATE intentos = LEAST(intentos + 1, 1000000)""",
            (firma, ventana),
        )
        cantidad = consultar(
            "SELECT intentos FROM limites_peticion WHERE huella = %s AND ventana = %s",
            (firma, ventana), uno=True,
        )["intentos"]
    if cantidad > maximo:
        _rechazar_por_cuota()
