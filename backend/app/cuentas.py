"""Activación, referidos y emisión de credenciales del marketplace."""
import secrets

from flask import abort, current_app

from . import confirmaciones, correo, creditos
from .db import auditar, consultar, ejecutar, transaccion
from .seguridad import huella, password_valida


def preparar_perfil(cuenta_id: int, presentacion: str = "", referido_por: int | None = None):
    ejecutar(
        """INSERT INTO perfiles_marketplace (cuenta_id, presentacion, referido_por, codigo_referido)
           VALUES (%s, %s, %s, %s)""",
        (cuenta_id, presentacion, referido_por, secrets.token_hex(8).upper()),
    )
    ejecutar("INSERT INTO monederos (cuenta_id) VALUES (%s)", (cuenta_id,))


def perfil_completo(cuenta) -> bool:
    return len(cuenta["nombre"].strip()) >= 3 and len(cuenta["presentacion"].strip()) >= 24


def decidir(cuenta_id: int, aceptar: bool, actor_id: int | None = None) -> bool:
    with transaccion():
        cuenta = consultar(
            """SELECT c.id, c.nombre, c.email, c.estado, p.presentacion, p.referido_por, p.correo_confirmado_en
               FROM cuentas c JOIN perfiles_marketplace p ON p.cuenta_id = c.id
               WHERE c.id = %s AND c.rol IN ('desarrollador','empresa') FOR UPDATE""",
            (cuenta_id,), uno=True,
        )
        if cuenta is None:
            abort(404, description="La solicitud no existe.")
        if cuenta["estado"] != "pendiente":
            return False
        es_bot = actor_id is None
        if es_bot and (not perfil_completo(cuenta) or cuenta["correo_confirmado_en"] is None):
            return False
        if aceptar and cuenta["correo_confirmado_en"] is None:
            abort(409, description="La solicitud requiere confirmar el correo.")
        estado = "activo" if aceptar else "rechazado"
        ejecutar("UPDATE cuentas SET estado = %s WHERE id = %s", (estado, cuenta_id))
        if aceptar:
            ejecutar(
                """UPDATE perfiles_marketplace SET codigo_referido = %s
                   WHERE cuenta_id = %s AND codigo_referido IS NULL""",
                (secrets.token_hex(8).upper(), cuenta_id),
            )
            correo.encolar(
                cuenta_id, "aprobacion", cuenta["email"], "Acceso a AI Agent Marketplace",
                "Tu cuenta está activa. Ingresa a Marketplace y emite tu clave de API desde Mi cuenta.",
            )
            referido_por = cuenta["referido_por"]
            if referido_por:
                creditos.monedero(referido_por, bloquear=True)
                creditos.movimiento(referido_por, 500, "referido", cuenta_id)
            accion = "cuenta_aprobada_robot" if es_bot else "cuenta_aprobada"
        else:
            confirmaciones.cancelar(cuenta_id)
            correo.encolar(
                cuenta_id, "rechazo", cuenta["email"], "Solicitud revisada",
                "El equipo de administración rechazó tu solicitud de activación.",
            )
            accion = "cuenta_rechazada"
        auditar(accion, cuenta_id, actor_id)
        return True


def aprobar_completas() -> int:
    candidatas = consultar(
        """SELECT c.id FROM cuentas c JOIN perfiles_marketplace p ON p.cuenta_id = c.id
           WHERE c.estado = 'pendiente' AND c.rol IN ('empresa','desarrollador')
             AND p.correo_confirmado_en IS NOT NULL
             AND CHAR_LENGTH(TRIM(c.nombre)) >= 3 AND CHAR_LENGTH(TRIM(p.presentacion)) >= 24
           ORDER BY c.id LIMIT 30"""
    )
    return sum(decidir(fila["id"], aceptar=True) for fila in candidatas)


def cambiar_clave(cuenta_id: int, password: str, *, revocar: bool = False) -> str | None:
    with transaccion():
        cuenta = consultar(
            """SELECT c.password_hash, p.clave_api_hash FROM cuentas c
               JOIN perfiles_marketplace p ON p.cuenta_id = c.id
               WHERE c.id = %s AND c.estado = 'activo' FOR UPDATE""",
            (cuenta_id,), uno=True,
        )
        if cuenta is None or not password_valida(cuenta["password_hash"], password):
            abort(403, description="La contraseña de la cuenta es incorrecta.")
        if revocar:
            ejecutar(
                "UPDATE perfiles_marketplace SET clave_api_hash = NULL, clave_api_vence_en = NULL WHERE cuenta_id = %s",
                (cuenta_id,),
            )
            if cuenta["clave_api_hash"] is not None:
                auditar("clave_revocada", cuenta_id, cuenta_id)
            return None
        clave = f"mkt_{secrets.token_urlsafe(32)}"
        ejecutar(
            """UPDATE perfiles_marketplace SET clave_api_hash = %s,
               clave_api_vence_en = UTC_TIMESTAMP(6) + INTERVAL %s DAY WHERE cuenta_id = %s""",
            (huella(clave), current_app.config["CLAVE_API_VIGENCIA_DIAS"], cuenta_id),
        )
        accion = "clave_emitida" if cuenta["clave_api_hash"] is None else "clave_rotada"
        auditar(accion, cuenta_id, cuenta_id)
        return clave
