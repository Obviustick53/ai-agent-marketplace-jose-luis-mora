"""Prueba de posesión de correo para cuentas pendientes."""
import re
import secrets

from flask import abort, current_app

from . import correo
from .db import auditar, consultar, ejecutar, transaccion
from .seguridad import huella, password_valida

PATRON_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")


def cancelar(cuenta_id: int):
    """Retira la confirmación y sus envíos pendientes bajo el bloqueo de la cuenta."""
    ejecutar("DELETE FROM confirmaciones_correo WHERE cuenta_id = %s", (cuenta_id,))
    ejecutar("DELETE FROM correos_pendientes WHERE cuenta_id = %s AND tipo = 'registro'", (cuenta_id,))


def enviar(cuenta_id: int, email: str):
    cancelar(cuenta_id)
    token = secrets.token_urlsafe(32)
    plazo = current_app.config["CONFIRMACION_VIGENCIA_SEGUNDOS"]
    ejecutar(
        """INSERT INTO confirmaciones_correo (cuenta_id, huella, vence_en)
           VALUES (%s, %s, UTC_TIMESTAMP(6) + INTERVAL %s SECOND)""",
        (cuenta_id, huella(token), plazo),
    )
    enlace = f"{current_app.config['MARKETPLACE_ORIGEN']}/confirmar#token={token}"
    correo.encolar(
        cuenta_id, "registro", email, "Confirma tu correo de AI Agent Marketplace",
        f"Abre este enlace y confirma la dirección para que se revise tu solicitud:\n\n{enlace}\n\n"
        "El enlace vence y admite un solo uso. Si no solicitaste el registro, puedes ignorar el mensaje.",
    )


def confirmar(token, password: str):
    error = "La confirmación no está disponible. Solicita un enlace nuevo."
    if not isinstance(token, str) or not PATRON_TOKEN.fullmatch(token):
        abort(410, description=error)
    firma = huella(token)
    with transaccion():
        candidata = consultar("SELECT cuenta_id FROM confirmaciones_correo WHERE huella = %s", (firma,), uno=True)
        if candidata is None:
            abort(410, description=error)
        cuenta_id = candidata["cuenta_id"]
        cuenta = consultar("SELECT estado, password_hash FROM cuentas WHERE id = %s FOR UPDATE", (cuenta_id,), uno=True)
        prueba = consultar(
            """SELECT cuenta_id FROM confirmaciones_correo
               WHERE cuenta_id = %s AND huella = %s AND vence_en > UTC_TIMESTAMP(6)""",
            (cuenta_id, firma), uno=True,
        )
        if prueba is None or cuenta["estado"] != "pendiente":
            abort(410, description=error)
        if not password_valida(cuenta["password_hash"], password):
            abort(403, description="La contraseña del registro es incorrecta.")
        ejecutar(
            "UPDATE perfiles_marketplace SET correo_confirmado_en = UTC_TIMESTAMP(6) WHERE cuenta_id = %s",
            (cuenta_id,),
        )
        cancelar(cuenta_id)
        auditar("correo_confirmado", cuenta_id, cuenta_id)
