"""Activación, referidos y emisión de credenciales del marketplace."""
import secrets

from flask import abort

from . import correo, creditos
from .db import auditar, consultar, ejecutar, transaccion
from .seguridad import huella


def preparar_perfil(cuenta_id: int, presentacion: str = "", referido_por: int | None = None):
    ejecutar(
        "INSERT INTO perfiles_marketplace (cuenta_id, presentacion, referido_por) VALUES (%s, %s, %s)",
        (cuenta_id, presentacion, referido_por),
    )
    ejecutar("INSERT INTO monederos (cuenta_id) VALUES (%s)", (cuenta_id,))


def emitir_clave(cuenta_id: int, email: str):
    """Guarda solo la huella de la clave y protege el mensaje hasta enviarlo."""
    clave = f"mkt_{secrets.token_urlsafe(32)}"
    codigo = secrets.token_hex(8).upper()
    ejecutar(
        """UPDATE perfiles_marketplace
           SET clave_api_hash = %s, codigo_referido = COALESCE(codigo_referido, %s)
           WHERE cuenta_id = %s""",
        (huella(clave), codigo, cuenta_id),
    )
    ejecutar("DELETE FROM correos_pendientes WHERE cuenta_id = %s AND tipo = 'clave'", (cuenta_id,))
    correo.encolar(
        cuenta_id, "clave", email, "Acceso a AI Agent Marketplace",
        f"Tu cuenta está activa.\n\nClave de API: {clave}\n\n"
        "Solo la última clave emitida es válida. Úsala como Authorization: Bearer en el entorno de pruebas.",
    )


def perfil_completo(cuenta) -> bool:
    return len(cuenta["nombre"].strip()) >= 3 and len(cuenta["presentacion"].strip()) >= 24


def decidir(cuenta_id: int, aceptar: bool, actor_id: int | None = None) -> bool:
    with transaccion():
        cuenta = consultar(
            """SELECT c.id, c.nombre, c.email, c.estado, p.presentacion, p.referido_por
               FROM cuentas c JOIN perfiles_marketplace p ON p.cuenta_id = c.id
               WHERE c.id = %s AND c.rol IN ('desarrollador','empresa') FOR UPDATE""",
            (cuenta_id,), uno=True,
        )
        if cuenta is None:
            abort(404, description="La solicitud no existe.")
        if cuenta["estado"] != "pendiente":
            return False
        es_bot = actor_id is None
        if es_bot and not perfil_completo(cuenta):
            return False
        estado = "activo" if aceptar else "rechazado"
        ejecutar("UPDATE cuentas SET estado = %s WHERE id = %s", (estado, cuenta_id))
        if aceptar:
            emitir_clave(cuenta_id, cuenta["email"])
            referido_por = cuenta["referido_por"]
            if referido_por:
                creditos.monedero(referido_por, bloquear=True)
                creditos.movimiento(referido_por, 500, "referido", cuenta_id)
            accion = "cuenta_aprobada_robot" if es_bot else "cuenta_aprobada"
        else:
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
             AND CHAR_LENGTH(TRIM(c.nombre)) >= 3 AND CHAR_LENGTH(TRIM(p.presentacion)) >= 24
           ORDER BY c.id LIMIT 30"""
    )
    return sum(decidir(fila["id"], aceptar=True) for fila in candidatas)


def rotar_clave(cuenta_id: int):
    with transaccion():
        cuenta = consultar(
            "SELECT id, email FROM cuentas WHERE id = %s AND estado = 'activo' FOR UPDATE",
            (cuenta_id,), uno=True,
        )
        if cuenta is None:
            abort(403, description="Se requiere una cuenta activa.")
        emitir_clave(cuenta_id, cuenta["email"])
        auditar("clave_rotada", cuenta_id, cuenta_id)
