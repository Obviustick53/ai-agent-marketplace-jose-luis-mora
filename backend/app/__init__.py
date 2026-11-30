"""Fábrica de la aplicación Flask."""
from datetime import datetime, timezone
import logging

from flask import Flask, jsonify, request
from flask.json.provider import DefaultJSONProvider
from mysql.connector import Error as ErrorDb
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from . import api_externa, db, rutas_admin, rutas_auth, rutas_catalogo, rutas_generales, rutas_internas, rutas_operaciones
from .config import cargar_configuracion
from .seguridad import verificar_csrf


class JsonUtc(DefaultJSONProvider):
    @staticmethod
    def default(valor):
        if isinstance(valor, datetime):
            return valor.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
        return DefaultJSONProvider.default(valor)


def create_app() -> Flask:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = Flask(__name__)
    app.config.update(cargar_configuracion())
    app.json = JsonUtc(app)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)

    for bp in (
        rutas_generales.bp, rutas_auth.bp, rutas_admin.bp, rutas_catalogo.bp,
        rutas_operaciones.bp, rutas_operaciones.bp_claves, rutas_internas.bp,
    ):
        app.register_blueprint(bp)
    app.teardown_appcontext(db.cerrar)
    app.before_request(verificar_csrf)

    @app.after_request
    def encabezados(respuesta):
        respuesta.headers["Cache-Control"] = "no-store"
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        return respuesta

    @app.errorhandler(HTTPException)
    def error_http(error):
        respuesta = jsonify(error=error.description or error.name)
        if error.code == 401 and request.blueprint == "api_claves":
            respuesta.headers["WWW-Authenticate"] = "Bearer"
        return respuesta, error.code

    @app.errorhandler(api_externa.ErrorApiExterna)
    def error_proveedor(_error):
        return jsonify(error="El proveedor de modelos no está disponible. Intente nuevamente."), 502

    @app.errorhandler(ErrorDb)
    def error_db(error):
        app.logger.error("Fallo de MySQL, código %s.", error.errno)
        if error.errno in (1205, 1213):
            return jsonify(error="La operación está ocupada. Reintente con la misma clave de operación."), 503
        return jsonify(error="No se pudo completar la operación."), 500

    @app.errorhandler(Exception)
    def error_inesperado(_error):
        app.logger.exception("Error no controlado.")
        return jsonify(error="Ocurrió un error interno."), 500

    return app
