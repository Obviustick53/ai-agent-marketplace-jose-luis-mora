"""Cola de invocaciones y liquidación de créditos."""
import logging

from flask import abort, current_app
from werkzeug.exceptions import TooManyRequests

from . import api_externa, creditos
from .db import actualizar, consultar, ejecutar, transaccion
from .seguridad import huella

log = logging.getLogger(__name__)
CAMPOS = """e.id, e.agente_id, a.nombre AS agente, e.programacion_id, e.origen, e.estado,
            e.costo_centavos, e.resultado, e.solicitada_en, e.vence_en, e.terminada_en"""


def _comprobar_cupo(cuenta_id: int):
    # Serializa las admisiones. Completar o fallar solo reduce la ocupación.
    consultar("SELECT tipo FROM cupos WHERE tipo = 'ejecuciones' FOR UPDATE", uno=True)
    cupo = consultar(
        """SELECT COUNT(*) AS total, COUNT(CASE WHEN cuenta_id = %s THEN 1 END) AS cuenta
           FROM ejecuciones WHERE estado IN ('en_cola', 'ejecutando')""",
        (cuenta_id,), uno=True,
    )
    if (cupo["cuenta"] >= current_app.config["COLA_MAX_CUENTA"]
            or cupo["total"] >= current_app.config["COLA_MAX_TOTAL"]):
        raise TooManyRequests(description="La cola de ejecuciones alcanzó su cupo. Intenta nuevamente.")


def encolar(agente, caja, prompt: str, identificador: str, origen="api", programacion_id=None):
    """Reserva crédito y crea una ejecución con el monedero bloqueado por el llamador."""
    cuenta_id = caja["cuenta_id"]
    firma = huella(f"{agente['id']}:{prompt}")
    anterior = consultar(
        "SELECT id, huella_solicitud FROM ejecuciones WHERE cuenta_id = %s AND identificador = %s",
        (cuenta_id, identificador), uno=True,
    )
    if anterior:
        if bytes(anterior["huella_solicitud"]) != firma:
            abort(409, description="La clave de la operación ya identifica otra ejecución.")
        return anterior["id"], False
    costo = agente["precio_centavos"]
    if caja["disponible_centavos"] < costo:
        abort(409, description="El saldo disponible es insuficiente para esta ejecución.")
    _comprobar_cupo(cuenta_id)
    ejecucion_id = ejecutar(
        """INSERT INTO ejecuciones
           (cuenta_id, agente_id, programacion_id, origen, identificador, huella_solicitud,
            modelo, prompt, costo_centavos, vence_en)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, UTC_TIMESTAMP(6) + INTERVAL %s SECOND)""",
        (cuenta_id, agente["id"], programacion_id, origen, identificador, firma, agente["modelo"], prompt, costo,
         current_app.config["COLA_VIGENCIA_SEGUNDOS"]),
    )
    ejecutar(
        "UPDATE monederos SET reservado_centavos = reservado_centavos + %s WHERE cuenta_id = %s",
        (costo, cuenta_id),
    )
    return ejecucion_id, True


def solicitar(cuenta_id: int, agente, prompt: str, identificador: str):
    with transaccion():
        caja = creditos.monedero(cuenta_id, bloquear=True)
        return encolar(agente, caja, prompt, f"api:{identificador}")


def obtener(cuenta_id: int, ejecucion_id: int):
    fila = consultar(
        f"""SELECT {CAMPOS} FROM ejecuciones e JOIN agentes a ON a.id = e.agente_id
            WHERE e.cuenta_id = %s AND e.id = %s""",
        (cuenta_id, ejecucion_id), uno=True,
    )
    if fila is None:
        abort(404, description="No se encontró esa ejecución en tu historial.")
    return fila


def historial(cuenta_id: int, cursor: int):
    return consultar(
        f"""SELECT {CAMPOS} FROM ejecuciones e JOIN agentes a ON a.id = e.agente_id
            WHERE e.cuenta_id = %s AND e.id < %s ORDER BY e.id DESC LIMIT 51""",
        (cuenta_id, cursor),
    )


def _finalizar(ejecucion_id: int, cuenta_id: int, esperado: str, estado: str, resultado: str):
    with transaccion():
        # Mismo orden que encolar. El reclamo solo bloquea la ejecución.
        creditos.monedero(cuenta_id, bloquear=True)
        fila = consultar(
            """SELECT costo_centavos FROM ejecuciones
               WHERE id = %s AND cuenta_id = %s AND estado = %s FOR UPDATE""",
            (ejecucion_id, cuenta_id, esperado), uno=True,
        )
        if fila is None:
            return
        costo = fila["costo_centavos"]
        ejecutar(
            "UPDATE monederos SET reservado_centavos = reservado_centavos - %s WHERE cuenta_id = %s",
            (costo, cuenta_id),
        )
        if estado == "completada":
            creditos.movimiento(cuenta_id, -costo, "cargo", ejecucion_id)
        ejecutar(
            """UPDATE ejecuciones SET estado = %s, resultado = %s, prompt = NULL, terminada_en = UTC_TIMESTAMP(6)
               WHERE id = %s""",
            (estado, resultado, ejecucion_id),
        )


def _liberar_vencidas():
    en_cola = consultar(
        """SELECT id, cuenta_id FROM ejecuciones WHERE estado = 'en_cola'
           AND vence_en <= UTC_TIMESTAMP(6) ORDER BY vence_en, id LIMIT 20"""
    )
    for fila in en_cola:
        _finalizar(fila["id"], fila["cuenta_id"], "en_cola", "fallida",
                   "Venció el tiempo de espera en cola. Se liberó el crédito reservado.")
    interrumpidas = consultar(
        """SELECT id, cuenta_id FROM ejecuciones WHERE estado = 'ejecutando'
           AND reclamada_en <= UTC_TIMESTAMP(6) - INTERVAL 60 SECOND ORDER BY reclamada_en, id LIMIT 20"""
    )
    for fila in interrumpidas:
        _finalizar(fila["id"], fila["cuenta_id"], "ejecutando", "fallida",
                   "La ejecución se interrumpió. Se liberó el crédito reservado.")


def procesar() -> bool:
    _liberar_vencidas()
    with transaccion():
        fila = consultar(
            """SELECT id, cuenta_id, modelo, prompt FROM ejecuciones
               WHERE estado = 'en_cola' AND vence_en > UTC_TIMESTAMP(6)
               ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED""",
            uno=True,
        )
        if fila is None:
            return False
        reclamada = actualizar(
            """UPDATE ejecuciones SET estado = 'ejecutando', reclamada_en = UTC_TIMESTAMP(6)
               WHERE id = %s AND vence_en > UTC_TIMESTAMP(6)""",
            (fila["id"],),
        )
        if not reclamada:
            return False

    # La llamada externa ocurre después de confirmar el reclamo y soltar los bloqueos.
    try:
        resultado = api_externa.completar(fila["modelo"], fila["prompt"])
    except api_externa.ErrorApiExterna:
        log.warning("El proveedor no completó la ejecución #%s.", fila["id"])
        _finalizar(fila["id"], fila["cuenta_id"], "ejecutando", "fallida",
                   "El proveedor no respondió correctamente. Se liberó el crédito reservado.")
    else:
        _finalizar(fila["id"], fila["cuenta_id"], "ejecutando", "completada", resultado)
    return True
