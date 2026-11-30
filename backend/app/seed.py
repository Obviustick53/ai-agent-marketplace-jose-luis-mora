"""Instala las tablas y crea datos ficticios reproducibles."""
import os

from flask import current_app

from . import create_app, creditos, cuentas, validacion
from .config import RAIZ, secreto
from .db import conexion, consultar, ejecutar, transaccion
from .seguridad import ROLES_NEGOCIO, hash_password


def instalar_esquema():
    with conexion().cursor() as cursor:
        for archivo in sorted((RAIZ / "database" / "init").glob("*.sql")):
            cursor.execute(archivo.read_text(encoding="utf-8"))
            while cursor.nextset():
                pass


def crear_cuenta(datos: dict, password: str) -> int:
    email = validacion.correo(datos["email"])
    rol = datos["rol"]
    estado = datos.get("estado", "activo")
    with transaccion():
        existente = consultar("SELECT id, rol, estado, password_hash FROM cuentas WHERE email = %s FOR UPDATE", (email,), uno=True)
        if existente:
            cuenta_id = existente["id"]
            if existente["rol"] != rol:
                raise ValueError(f"La cuenta semilla {email} tiene otro rol en la base de datos.")
            if not existente["password_hash"].startswith("scrypt:"):
                ejecutar("UPDATE cuentas SET password_hash = %s WHERE id = %s", (hash_password(password), cuenta_id))
            estado = existente["estado"]
        else:
            cuenta_id = ejecutar(
                "INSERT INTO cuentas (nombre, email, password_hash, rol, estado) VALUES (%s, %s, %s, %s, %s)",
                (datos["nombre"], email, hash_password(password), rol, estado),
            )
        if rol in ROLES_NEGOCIO:
            perfil = consultar(
                "SELECT clave_api_hash FROM perfiles_marketplace WHERE cuenta_id = %s", (cuenta_id,), uno=True,
            )
            if perfil is None:
                cuentas.preparar_perfil(cuenta_id, datos.get("presentacion", "Cuenta ficticia para revisar el marketplace."))
                if estado == "activo":
                    creditos.movimiento(cuenta_id, datos.get("saldo_centavos", 2500), "saldo_inicial", cuenta_id)
            if estado == "activo" and (perfil is None or perfil["clave_api_hash"] is None):
                cuentas.emitir_clave(cuenta_id, email)
        return cuenta_id


def crear_agentes(autor_id: int):
    datos = (
        ("Eco de mensajes", "Devuelve el mensaje de entrada para comprobar una integración con la API.",
         "Utilidades", "simulado/eco-1", "eco-mensajes", 125, "aprobado"),
        ("Resumen de texto", "Extrae las ideas iniciales de un texto breve en la demostración.",
         "Productividad", "simulado/resumen-1", "resumen-texto", 250, "aprobado"),
        ("Respuesta pausada", "Modelo de demostración con cinco segundos de latencia.",
         "Utilidades", "simulado/lento-1", "respuesta-pausada", 175, "aprobado"),
        ("Notas de reunión", "Ejemplo de agente enviado para revisión por administración.",
         "Productividad", "simulado/resumen-1", "notas-reunion", 300, "pendiente"),
    )
    with transaccion():
        for agente in datos:
            if not consultar("SELECT id FROM agentes WHERE slug_prueba = %s", (agente[4],), uno=True):
                ejecutar(
                    """INSERT INTO agentes
                       (autor_id, nombre, descripcion, categoria, modelo, slug_prueba, precio_centavos, estado)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                    (autor_id, *agente),
                )


def main():
    app = create_app()
    with app.app_context():
        instalar_esquema()
        password_admin = secreto("ADMIN_PASSWORD", 12)
        administrador = os.environ.get("ADMIN_EMAIL", "admin@marketplace.test")
        respaldo = "admin2@marketplace.test" if administrador.lower() != "admin2@marketplace.test" else "admin-respaldo@marketplace.test"
        crear_cuenta({"nombre": "Administrador principal", "email": administrador, "rol": "admin"}, password_admin)
        crear_cuenta({"nombre": "Administrador de revisión", "email": respaldo, "rol": "admin"}, password_admin)

        password_demo = secreto("SEED_PASSWORD", 12)
        cuenta_demo = {}
        for datos in current_app.config["CASO"]["cuentas_prueba"]:
            cuenta_demo[datos["email"]] = crear_cuenta(datos, password_demo)
        crear_agentes(cuenta_demo["dev1@marketplace.test"])
    print("Esquema y datos de demostración disponibles.", flush=True)


if __name__ == "__main__":
    main()
