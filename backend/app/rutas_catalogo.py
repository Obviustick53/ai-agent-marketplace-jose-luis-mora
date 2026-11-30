"""Catálogo visible y publicación por desarrolladores."""
from flask import Blueprint, abort, jsonify, request

from . import api_externa, catalogo, validacion
from .seguridad import limitar, rol_requerido, usuario_actual

bp = Blueprint("catalogo", __name__, url_prefix="/api")


@bp.get("/catalogo")
def index():
    termino = validacion.texto(request.args.get("q", ""), "La búsqueda", 120, 0)
    filas = catalogo.publicados(termino, validacion.pagina())
    return jsonify(agentes=filas[:50], antes_de=filas[49]["id"] if len(filas) > 50 else None)


@bp.get("/catalogo/<int:agente_id>")
def agente(agente_id):
    fila = catalogo.publicado(agente_id)
    if fila is None:
        abort(404, description="El agente no está publicado.")
    return jsonify(agente=fila)


@bp.get("/agentes/propios")
@rol_requerido("desarrollador")
def propios():
    return jsonify(agentes=catalogo.del_autor(usuario_actual()["id"]))


@bp.get("/agentes/modelos")
@rol_requerido("desarrollador")
def modelos():
    limitar("modelos", str(usuario_actual()["id"]), 20)
    return jsonify(modelos=api_externa.modelos())


@bp.post("/agentes")
@rol_requerido("desarrollador")
def publicar():
    autor_id = usuario_actual()["id"]
    limitar("publicacion", str(autor_id), 12)
    agente_id = catalogo.publicar(autor_id, validacion.objeto())
    return jsonify(id=agente_id, estado="pendiente"), 201
