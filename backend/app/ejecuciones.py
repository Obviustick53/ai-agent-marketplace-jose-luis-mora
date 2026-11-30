"""Cola de invocaciones y liquidación de créditos."""
import logging

from flask import abort

from . import api_externa, creditos
from .db import consultar, ejecutar, transaccion
from .seguridad import huella

log = logging.getLogger(__name__)
CAMPOS = """e.id, e.agente_id, a.nombre AS agente, e.programacion_id, e.origen, e.estado,
            e.costo_centavos, e.resultado, e.solicitada_en, e.terminada_en"""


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
    ejecucion_id = ejecutar(
        """INSERT INTO ejecuciones
           (cuenta_id, agente_id, programacion_id, origen, identificador, huella_solicitud, modelo, prompt, costo_centavos)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (cuenta_id, agente["id"], programacion_id, origen, identificador, firma, agente["modelo"], prompt, costo),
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


def _finalizar(ejecucion_id: int, estado: str, resultado: str):
    with transaccion():
        fila = consultar(
            "SELECT cuenta_id, costo_centavos, estado FROM ejecuciones WHERE id = %s FOR UPDATE",
            (ejecucion_id,), uno=True,
        )
        if fila is None or fila["estado"] != "ejecutando":
            return
        cuenta_id, costo = fila["cuenta_id"], fila["costo_centavos"]
        creditos.monedero(cuenta_id, bloquear=True)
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


def procesar() -> bool:
    vencidas = consultar(
        """SELECT id FROM ejecuciones WHERE estado = 'ejecutando'
           AND reclamada_en < UTC_TIMESTAMP(6) - INTERVAL 60 SECOND ORDER BY reclamada_en LIMIT 20"""
    )
    for vencida in vencidas:
        _finalizar(vencida["id"], "fallida", "La ejecución se interrumpió. Se liberó el crédito reservado.")
    with transaccion():
        fila = consultar(
            """SELECT id, modelo, prompt FROM ejecuciones WHERE estado = 'en_cola'
               ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED""", uno=True,
        )
        if fila is None:
            return False
        ejecutar(
            "UPDATE ejecuciones SET estado = 'ejecutando', reclamada_en = UTC_TIMESTAMP(6) WHERE id = %s",
            (fila["id"],),
        )

    # La llamada externa ocurre después de confirmar el reclamo y soltar los bloqueos.
    try:
        resultado = api_externa.completar(fila["modelo"], fila["prompt"])
    except api_externa.ErrorApiExterna:
        log.warning("El proveedor no completó la ejecución #%s.", fila["id"])
        _finalizar(fila["id"], "fallida", "El proveedor no respondió correctamente. Se liberó el crédito reservado.")
    else:
        _finalizar(fila["id"], "completada", resultado)
    return True
