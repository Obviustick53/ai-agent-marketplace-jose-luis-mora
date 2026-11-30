"""API de operaciones del monedero, las ejecuciones y la programación."""
from flask import Blueprint, abort, g, jsonify, url_for

from . import catalogo, creditos, ejecuciones, programaciones, validacion
from .db import consultar
from .seguridad import ROLES_NEGOCIO, clave_requerida, limitar, rol_requerido, usuario_actual

bp = Blueprint("operaciones", __name__, url_prefix="/api")
bp_claves = Blueprint("api_claves", __name__, url_prefix="/api/v1")
negocio_requerido = rol_requerido(*ROLES_NEGOCIO)


@bp.get("/monedero")
@negocio_requerido
def monedero():
    return jsonify(monedero=creditos.monedero(usuario_actual()["id"]))


@bp.get("/movimientos")
@negocio_requerido
def movimientos():
    filas = consultar(
        """SELECT m.id, m.monto_centavos, m.tipo, m.referencia, m.creado_en, c.nombre AS contraparte
           FROM movimientos m
           LEFT JOIN transferencias t ON m.tipo IN ('recepcion', 'envio') AND t.id = m.referencia
           LEFT JOIN cuentas c ON c.id = IF(m.tipo = 'envio', t.receptor_id, t.emisor_id)
           WHERE m.cuenta_id = %s AND m.id < %s ORDER BY m.id DESC LIMIT 51""",
        (usuario_actual()["id"], validacion.pagina()),
    )
    return jsonify(movimientos=filas[:50], antes_de=filas[49]["id"] if len(filas) > 50 else None)


@bp.post("/transferencias")
@negocio_requerido
def transferir():
    cuenta_id = usuario_actual()["id"]
    limitar("transferencias", str(cuenta_id), 30)
    datos = validacion.objeto()
    receptor = validacion.correo(datos.get("email"))
    monto = validacion.entero(datos.get("monto_centavos"), "El monto en centavos", 1, validacion.MONTO_MAXIMO)
    transferencia_id, nueva = creditos.transferir(cuenta_id, receptor, monto, validacion.identificador_cliente())
    return jsonify(id=transferencia_id, monto_centavos=monto), 201 if nueva else 200


@bp.get("/ejecuciones")
@negocio_requerido
def historial():
    filas = ejecuciones.historial(usuario_actual()["id"], validacion.pagina())
    return jsonify(ejecuciones=filas[:50], antes_de=filas[49]["id"] if len(filas) > 50 else None)


@bp.get("/ejecuciones/<int:ejecucion_id>")
@negocio_requerido
def detalle(ejecucion_id):
    return jsonify(ejecucion=ejecuciones.obtener(usuario_actual()["id"], ejecucion_id))


def _invocar(agente, ruta_resultado="api_claves.estado_ejecucion"):
    if agente is None:
        abort(404, description="El agente no está publicado.")
    cuenta_id = g.titular_clave["id"]
    limitar("invocaciones", str(cuenta_id), 60)
    prompt = validacion.texto(validacion.objeto().get("prompt"), "El prompt", 2000)
    ejecucion_id, nueva = ejecuciones.solicitar(cuenta_id, agente, prompt, validacion.identificador_cliente())
    respuesta = jsonify(ejecucion=ejecuciones.obtener(cuenta_id, ejecucion_id))
    respuesta.headers["Location"] = url_for(ruta_resultado, ejecucion_id=ejecucion_id)
    return respuesta, 202 if nueva else 200


@bp.post("/ejecuciones/agentes/<int:agente_id>")
@negocio_requerido
@clave_requerida
def invocar_en_sesion(agente_id):
    if g.titular_clave["id"] != usuario_actual()["id"]:
        abort(403, description="La clave de API pertenece a otra cuenta. Usa la clave de tu perfil.")
    return _invocar(catalogo.publicado(agente_id), "operaciones.detalle")


@bp_claves.post("/agentes/<int:agente_id>/ejecutar")
@clave_requerida
def invocar(agente_id):
    return _invocar(catalogo.publicado(agente_id))


@bp_claves.post("/prueba/<slug>")
@clave_requerida
def invocar_endpoint_prueba(slug):
    return _invocar(catalogo.publicado(slug=slug))


@bp_claves.get("/ejecuciones/<int:ejecucion_id>")
@clave_requerida
def estado_ejecucion(ejecucion_id):
    return jsonify(ejecucion=ejecuciones.obtener(g.titular_clave["id"], ejecucion_id))


@bp.get("/programaciones")
@negocio_requerido
def listar_programaciones():
    return jsonify(programaciones=programaciones.listar(usuario_actual()["id"]))


@bp.post("/programaciones")
@negocio_requerido
def crear_programacion():
    cuenta_id = usuario_actual()["id"]
    limitar("programaciones", str(cuenta_id), 15)
    programa_id, nueva = programaciones.crear(cuenta_id, validacion.objeto(), validacion.identificador_cliente())
    return jsonify(id=programa_id), 201 if nueva else 200


@bp.patch("/programaciones/<int:programacion_id>")
@negocio_requerido
def cambiar_programacion(programacion_id):
    activa = validacion.objeto().get("activa")
    if type(activa) is not bool:
        abort(422, description="Indique si la programación debe quedar activa.")
    programaciones.cambiar_estado(usuario_actual()["id"], programacion_id, activa)
    return jsonify(id=programacion_id, activa=activa)
