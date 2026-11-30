"""Envío a Mailpit con una bandeja persistente para reintentar fallos de SMTP."""
from email.message import EmailMessage
import json
import logging
import smtplib

from cryptography.fernet import InvalidToken
from flask import current_app

from .db import consultar, ejecutar, transaccion

log = logging.getLogger(__name__)


def encolar(cuenta_id: int, tipo: str, email: str, asunto: str, cuerpo: str):
    payload = json.dumps({"email": email, "asunto": asunto, "cuerpo": cuerpo}).encode("utf-8")
    cifrado = current_app.config["CIFRADOR_CORREO"].encrypt(payload)
    ejecutar(
        "INSERT INTO correos_pendientes (cuenta_id, tipo, cifrado) VALUES (%s, %s, %s)",
        (cuenta_id, tipo, cifrado),
    )


def _enviar(email: str, asunto: str, cuerpo: str):
    mensaje = EmailMessage()
    mensaje["From"] = current_app.config["MAIL_FROM"]
    mensaje["To"] = email
    mensaje["Subject"] = asunto
    mensaje.set_content(cuerpo)
    with smtplib.SMTP(current_app.config["SMTP_HOST"], current_app.config["SMTP_PORT"], timeout=4) as smtp:
        smtp.send_message(mensaje)


def despachar_correo() -> bool:
    with transaccion():
        correo = consultar(
            """SELECT id, cifrado FROM correos_pendientes WHERE reintentar_en <= UTC_TIMESTAMP(6)
               ORDER BY reintentar_en, id LIMIT 1 FOR UPDATE SKIP LOCKED""",
            uno=True,
        )
        if correo is None:
            return False
        ejecutar(
            "UPDATE correos_pendientes SET reintentar_en = UTC_TIMESTAMP(6) + INTERVAL 60 SECOND WHERE id = %s",
            (correo["id"],),
        )
    try:
        payload = current_app.config["CIFRADOR_CORREO"].decrypt(bytes(correo["cifrado"]))
        _enviar(**json.loads(payload))
    except (OSError, smtplib.SMTPException, InvalidToken):
        log.warning("El correo #%s quedó pendiente de reintento.", correo["id"])
        return False
    ejecutar("DELETE FROM correos_pendientes WHERE id = %s", (correo["id"],))
    return True
