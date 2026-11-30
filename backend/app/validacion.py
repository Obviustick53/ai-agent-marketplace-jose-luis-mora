"""Validación de entradas en las fronteras de la API."""
import re
import secrets

from flask import abort, request

MONTO_MAXIMO = 100_000_000
ATOMO_CORREO = r"[a-z0-9!#$%&'*+/=?^_{}|~-]+"
ETIQUETA_DOMINIO = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
CORREO = re.compile(rf"{ATOMO_CORREO}(?:\.{ATOMO_CORREO})*@(?:{ETIQUETA_DOMINIO}\.)+[a-z]{{2,63}}")
IDENTIFICADOR = re.compile(r"[A-Za-z0-9._-]{1,64}")


def objeto():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        abort(400, description="Envíe un objeto JSON.")
    return datos


def texto(valor, campo: str, maximo: int, minimo: int = 1) -> str:
    if not isinstance(valor, str):
        abort(422, description=f"{campo} debe ser texto.")
    valor = valor.strip()
    if not minimo <= len(valor) <= maximo or "\x00" in valor:
        abort(422, description=f"{campo} debe tener entre {minimo} y {maximo} caracteres válidos.")
    try:
        valor.encode("utf-8")
    except UnicodeError:
        abort(422, description=f"{campo} contiene caracteres inválidos.")
    return valor


def correo(valor) -> str:
    email = texto(valor, "El correo", 254).lower()
    if not CORREO.fullmatch(email) or len(email.split("@")[0]) > 64:
        abort(422, description="Ingrese un correo válido.")
    return email


def entero(valor, campo: str, minimo: int, maximo: int) -> int:
    if type(valor) is not int or not minimo <= valor <= maximo:
        abort(422, description=f"{campo} debe ser un entero entre {minimo} y {maximo}.")
    return valor


def identificador_cliente() -> str:
    clave = request.headers.get("Idempotency-Key")
    if clave is None:
        return secrets.token_urlsafe(20)
    if not IDENTIFICADOR.fullmatch(clave):
        abort(400, description="El encabezado Idempotency-Key debe tener entre 1 y 64 caracteres alfanuméricos, puntos, guiones o guiones bajos.")
    return clave


def pagina(anterior: str = "antes_de") -> int:
    valor = request.args.get(anterior)
    if valor is None:
        return 9_007_199_254_740_991
    if not valor.isascii() or not valor.isdecimal() or len(valor) > 16:
        abort(400, description="El cursor de paginación no es válido.")
    return entero(int(valor), "El cursor", 1, 9_007_199_254_740_991)
