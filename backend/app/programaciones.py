"""Programaciones recurrentes y disparos por umbral de saldo."""
from datetime import timedelta

from flask import abort, current_app
from werkzeug.exceptions import TooManyRequests

from . import catalogo, creditos, ejecuciones, validacion
from .db import ahora_utc, consultar, ejecutar, transaccion


def _comprobar_cupo(cuenta_id: int):
    consultar("SELECT tipo FROM cupos WHERE tipo = 'programaciones' FOR UPDATE", uno=True)
    cupo = consultar(
        """SELECT COUNT(*) AS total, COUNT(CASE WHEN cuenta_id = %s THEN 1 END) AS cuenta
           FROM programaciones WHERE activa = 1""",
        (cuenta_id,), uno=True,
    )
    if (cupo["cuenta"] >= current_app.config["PROGRAMACIONES_MAX_CUENTA"]
            or cupo["total"] >= current_app.config["PROGRAMACIONES_MAX_TOTAL"]):
        abort(429, description="Se alcanzó el cupo de programaciones activas.")


def listar(cuenta_id: int):
    return consultar(
        """SELECT p.id, p.agente_id, a.nombre AS agente, p.tipo, p.intervalo_segundos, p.umbral_centavos,
                  p.activa, p.proxima_en, p.ultimo_estado, p.creada_en
           FROM programaciones p JOIN agentes a ON a.id = p.agente_id
           WHERE p.cuenta_id = %s ORDER BY p.id DESC""",
        (cuenta_id,),
    )


def crear(cuenta_id: int, datos: dict, identificador: str):
    agente_id = validacion.entero(datos.get("agente_id"), "El agente", 1, 9_007_199_254_740_991)
    prompt = validacion.texto(datos.get("prompt"), "El prompt", 2000)
    tipo = datos.get("tipo")
    if tipo not in ("recurrente", "condicional"):
        abort(422, description="Elija una programación recurrente o por saldo.")
    intervalo = umbral = None
    if tipo == "recurrente":
        intervalo = validacion.entero(datos.get("intervalo_segundos"), "El intervalo", 5, 604800)
    else:
        umbral = validacion.entero(datos.get("umbral_centavos"), "El umbral", 0, creditos.SALDO_MAXIMO)
    if not catalogo.publicado(agente_id):
        abort(404, description="El agente no está publicado.")

    with transaccion():
        creditos.monedero(cuenta_id, bloquear=True)
        anterior = consultar(
            """SELECT id, agente_id, tipo, prompt, intervalo_segundos, umbral_centavos
               FROM programaciones WHERE cuenta_id = %s AND identificador = %s""",
            (cuenta_id, identificador), uno=True,
        )
        if anterior:
            parametros = (anterior["agente_id"], anterior["tipo"], anterior["prompt"],
                          anterior["intervalo_segundos"], anterior["umbral_centavos"])
            if parametros != (agente_id, tipo, prompt, intervalo, umbral):
                abort(409, description="La clave de la operación ya identifica otra programación.")
            return anterior["id"], False
        _comprobar_cupo(cuenta_id)
        proxima = ahora_utc() + timedelta(seconds=intervalo or 0)
        programacion_id = ejecutar(
            """INSERT INTO programaciones
               (cuenta_id, agente_id, tipo, prompt, intervalo_segundos, umbral_centavos, proxima_en, identificador)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (cuenta_id, agente_id, tipo, prompt, intervalo, umbral, proxima, identificador),
        )
        return programacion_id, True


def cambiar_estado(cuenta_id: int, programacion_id: int, activa: bool):
    with transaccion():
        fila = consultar(
            """SELECT activa, intervalo_segundos FROM programaciones
               WHERE id = %s AND cuenta_id = %s FOR UPDATE""",
            (programacion_id, cuenta_id), uno=True,
        )
        if fila is None:
            abort(404, description="La programación no existe.")
        if bool(fila["activa"]) != activa:
            if activa:
                _comprobar_cupo(cuenta_id)
            proxima = ahora_utc() + timedelta(seconds=fila["intervalo_segundos"] or 0)
            ejecutar(
                """UPDATE programaciones SET activa = %s, proxima_en = %s, ultimo_estado = %s WHERE id = %s""",
                (activa, proxima, "programada" if activa else "pausada", programacion_id),
            )


def _evaluar(programacion_id: int) -> bool:
    with transaccion():
        fila = consultar(
            """SELECT p.*, c.estado AS estado_cuenta FROM programaciones p JOIN cuentas c ON c.id = p.cuenta_id
               WHERE p.id = %s AND p.activa = 1 AND p.proxima_en <= UTC_TIMESTAMP(6) FOR UPDATE OF p""",
            (programacion_id,), uno=True,
        )
        if fila is None:
            return False
        agente = catalogo.publicado(fila["agente_id"])
        if agente is None or fila["estado_cuenta"] != "activo":
            ejecutar(
                "UPDATE programaciones SET activa = 0, ultimo_estado = 'pausada' WHERE id = %s",
                (programacion_id,),
            )
            return False

        caja = creditos.monedero(fila["cuenta_id"], bloquear=True)
        saldo = caja["disponible_centavos"]
        ahora = ahora_utc()
        armada = bool(fila["armada"])
        se_cumple = True
        if fila["tipo"] == "recurrente":
            intervalo = timedelta(seconds=fila["intervalo_segundos"])
            # Avanza al primer período futuro, sin acumular invocaciones del tiempo fuera de línea.
            proxima = fila["proxima_en"] + (1 + (ahora - fila["proxima_en"]) // intervalo) * intervalo
        else:
            por_encima = saldo > fila["umbral_centavos"]
            armada = armada or not por_encima
            se_cumple = por_encima and armada
            proxima = ahora + timedelta(seconds=1)

        nuevo_estado = "esperando_umbral"
        if se_cumple and saldo < agente["precio_centavos"]:
            nuevo_estado = "saldo_insuficiente"
        elif se_cumple:
            identificador = f"programa:{programacion_id}:{fila['proxima_en'].isoformat()}"
            try:
                ejecuciones.encolar(agente, caja, fila["prompt"], identificador, fila["tipo"], programacion_id)
            except TooManyRequests:
                nuevo_estado = "cupo_agotado"
            else:
                nuevo_estado = "en_cola"
                if fila["tipo"] == "condicional":
                    armada = False
        ejecutar(
            """UPDATE programaciones SET proxima_en = %s, armada = %s, ultimo_estado = %s WHERE id = %s""",
            (proxima, armada, nuevo_estado, programacion_id),
        )
        return nuevo_estado == "en_cola"


def despachar() -> int:
    candidatas = consultar(
        """SELECT id FROM programaciones WHERE activa = 1 AND proxima_en <= UTC_TIMESTAMP(6)
           ORDER BY proxima_en, id LIMIT 30"""
    )
    return sum(_evaluar(fila["id"]) for fila in candidatas)
