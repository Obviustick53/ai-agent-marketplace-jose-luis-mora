"""Prueba los flujos de la instalación local con datos ficticios adicionales."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener
from uuid import uuid4

RAIZ = Path(__file__).resolve().parents[1]


def configuracion():
    return {
        clave: valor.strip().strip("'\"")
        for linea in (RAIZ / ".env").read_text(encoding="utf-8").splitlines()
        if linea and not linea.startswith("#") and "=" in linea
        for clave, valor in [linea.split("=", 1)]
    }


class Cliente:
    def __init__(self, origen):
        self.origen = origen
        self.http = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
        self.csrf = None

    def pedir(self, ruta, estado=200, *, cuerpo=None, metodo="GET", clave=None, operacion=None, csrf=True):
        headers = {"Accept": "application/json"}
        datos = None
        if cuerpo is not None:
            headers["Content-Type"] = "application/json"
            datos = json.dumps(cuerpo).encode()
        if clave:
            headers["Authorization"] = "Bearer " + clave
        if operacion:
            headers["Idempotency-Key"] = operacion
        if csrf and self.csrf:
            headers["X-CSRF-Token"] = self.csrf
        peticion = Request(self.origen + ruta, data=datos, headers=headers, method=metodo)
        try:
            respuesta = self.http.open(peticion, timeout=10)
        except HTTPError as error:
            respuesta = error
        with respuesta:
            admitidos = estado if isinstance(estado, tuple) else (estado,)
            if respuesta.status not in admitidos:
                detalle = json.loads(respuesta.read()).get("error", "") if respuesta.headers.get_content_type() == "application/json" else ""
                raise AssertionError(f"{metodo} {ruta}: esperado {estado}, recibido {respuesta.status}. {detalle}")
            if respuesta.headers.get_content_type() != "application/json":
                return {}
            contenido = json.load(respuesta)
        if contenido.get("csrf_token"):
            self.csrf = contenido["csrf_token"]
        return contenido

    def post(self, ruta, datos=None, estado=200, **opciones):
        return self.pedir(ruta, estado, cuerpo={} if datos is None else datos, metodo="POST", **opciones)

    def ingresar(self, email, password, estado=200):
        self.pedir("/api/auth/yo")
        return self.post("/api/auth/ingresar", {"email": email, "password": password}, estado)

    def saldo(self):
        return self.pedir("/api/monedero")["monedero"]["disponible_centavos"]


def esperar(consulta, descripcion, segundos=25):
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        resultado = consulta()
        if resultado:
            return resultado
        time.sleep(0.7)
    raise AssertionError(f"Tiempo agotado mientras se comprobaba {descripcion}.")


def mensaje(buzon, email, asunto, clave_anterior=None):
    mensajes = buzon.pedir("/api/v1/messages?limit=150").get("messages", [])
    for item in mensajes:
        if item["Subject"] != asunto or not any(destino["Address"] == email for destino in item["To"]):
            continue
        if asunto != "Acceso a AI Agent Marketplace":
            return item["ID"]
        contenido = buzon.pedir("/api/v1/message/" + item["ID"])
        clave = re.search(r"mkt_[A-Za-z0-9_-]{43}", contenido.get("Text", ""))
        if clave and clave.group(0) != clave_anterior:
            return clave.group(0)
    return None


def clave_correo(buzon, email, anterior=None):
    return esperar(lambda: mensaje(buzon, email, "Acceso a AI Agent Marketplace", anterior), "la clave de API en Mailpit")


def transferir(cliente, email, monto, *, operacion=None, estado=201):
    return cliente.post("/api/transferencias", {"email": email, "monto_centavos": monto}, estado, operacion=operacion)


def completada(cliente, id_ejecucion):
    fila = cliente.pedir(f"/api/ejecuciones/{id_ejecucion}")["ejecucion"]
    return fila if fila["estado"] in ("completada", "fallida") else None


def ejecuciones_programa(cliente, id_programa):
    registros = cliente.pedir("/api/ejecuciones")["ejecuciones"]
    return [item for item in registros if item["programacion_id"] == id_programa]


def terminadas(cliente, id_programa, cantidad):
    registros = ejecuciones_programa(cliente, id_programa)
    return registros if sum(item["estado"] == "completada" for item in registros) >= cantidad else None


def validar(base, buzon, config):
    sufijo = uuid4().hex[:9]
    email = f"revision-{sufijo}@marketplace.test"
    correo_robot = f"robot-{sufijo}@marketplace.test"
    correo_rechazo = f"rechazo-{sufijo}@marketplace.test"
    password = "Demostracion-" + uuid4().hex
    admin = Cliente(base)
    admin.ingresar(config["ADMIN_EMAIL"], config["ADMIN_PASSWORD"])
    otro_admin = Cliente(base)
    email_respaldo = "admin2@marketplace.test"
    if config["ADMIN_EMAIL"].lower() == email_respaldo:
        email_respaldo = "admin-respaldo@marketplace.test"
    otro_admin.ingresar(email_respaldo, config["ADMIN_PASSWORD"])

    referidor = Cliente(base)
    referidor.ingresar("empresa1@marketplace.test", config["SEED_PASSWORD"])
    perfil = referidor.pedir("/api/perfil")["cuenta"]
    assert perfil["rol"] == "empresa" and "password_hash" not in perfil and "clave_api_hash" not in perfil
    saldo_ref = referidor.saldo()
    anonimo = Cliente(base)
    anonimo.pedir("/api/auth/yo")
    registro = {"nombre": "Revisión de prueba", "email": email, "password": password, "rol": "empresa"}
    anonimo.post("/api/auth/registro", registro, 403, csrf=False)
    anonimo.post("/api/auth/registro", {**registro, "rol": "admin"}, 422)
    for correo_invalido in ("qa..local@marketplace.test", "qa@sub..marketplace.test"):
        anonimo.post("/api/auth/registro", {**registro, "email": correo_invalido}, 422)
    anonimo.post("/api/auth/registro", {**registro, "referido": perfil["codigo_referido"]}, 201)
    anonimo.ingresar(email, password, 403)
    solicitud = next(item for item in admin.pedir("/api/admin/cuentas")["cuentas"] if item["email"] == email)
    decision = f"/api/admin/cuentas/{solicitud['id']}/decision"
    admin.post(decision, {"aceptar": True})
    otro_admin.post(decision, {"aceptar": True}, 409)
    assert referidor.saldo() == saldo_ref + 500
    esperar(lambda: mensaje(buzon, email, "Solicitud de registro recibida"), "el correo de recepción")
    clave = clave_correo(buzon, email)
    usuario = Cliente(base)
    usuario.ingresar(email, password)
    usuario.pedir("/api/admin/cuentas", 403)
    usuario.post("/api/agentes", {}, 403)
    anonimo.post("/api/auth/registro", {**registro, "email": correo_rechazo}, 201)
    rechazo = next(item for item in admin.pedir("/api/admin/cuentas")["cuentas"] if item["email"] == correo_rechazo)
    admin.post(f"/api/admin/cuentas/{rechazo['id']}/decision", {"aceptar": False})
    anonimo.ingresar(correo_rechazo, password, 403)
    esperar(lambda: mensaje(buzon, correo_rechazo, "Solicitud revisada"), "el correo de rechazo")
    anonimo.post(
        "/api/auth/registro",
        {**registro, "email": correo_robot, "presentacion": "Este perfil cumple la revisión automática en la demostración."},
        201,
    )
    print("OK registro, permisos, aprobación manual, rechazo, referidos y correo", flush=True)

    desarrollador = Cliente(base)
    desarrollador.ingresar("dev2@marketplace.test", config["SEED_PASSWORD"])
    modelos = desarrollador.pedir("/api/agentes/modelos")["modelos"]
    assert any(modelo["id"] == "simulado/eco-1" for modelo in modelos)
    slug = f"prueba-{sufijo}"
    ficha = {
        "nombre": "Agente de verificación 100% " + sufijo,
        "descripcion": "Ejemplo ficticio para validar la publicación, ejecución y programación.",
        "categoria": "Validación",
        "modelo": "simulado/eco-1",
        "precio_centavos": 125,
        "slug_prueba": slug,
    }
    agente = desarrollador.post("/api/agentes", ficha, 201)["id"]
    anonimo.pedir(f"/api/catalogo/{agente}", 404)
    otro_admin.post(f"/api/admin/agentes/{agente}/decision", {"aceptar": True})
    publicado = anonimo.pedir(f"/api/catalogo/{agente}")["agente"]
    assert publicado["endpoint_prueba"] == f"/api/v1/prueba/{slug}"
    filtrados = anonimo.pedir("/api/catalogo?q=%25")["agentes"]
    assert any(ficha["id"] == agente for ficha in filtrados)
    assert all("%" in " ".join((ficha["nombre"], ficha["descripcion"], ficha["categoria"])) for ficha in filtrados)
    segundo = desarrollador.post("/api/agentes", {**ficha, "slug_prueba": slug + "-r"}, 201)["id"]
    admin.post(f"/api/admin/agentes/{segundo}/decision", {"aceptar": False})
    anonimo.pedir(f"/api/catalogo/{segundo}", 404)
    anonimo.post("/api/internal/aprobaciones", {}, 404)
    print("OK modelos, revisión de publicaciones, catálogo y red de robots", flush=True)

    api = Cliente(base)
    endpoint = publicado["endpoint_prueba"]
    prompt = {"prompt": "Mensaje ficticio para la prueba de eco"}
    api.post(endpoint, prompt, 401)
    api.post(endpoint, prompt, 409, clave=clave)
    endpoint_web = f"/api/ejecuciones/agentes/{agente}"
    clave_referidor = clave_correo(buzon, "empresa1@marketplace.test")
    usuario.post(endpoint_web, prompt, 403, clave=clave_referidor)
    assert usuario.saldo() == 0
    saldo_ref = referidor.saldo()
    idem_transferencia = uuid4().hex
    envio = transferir(referidor, email, 2000, operacion=idem_transferencia)
    assert envio["id"] == transferir(referidor, email, 2000, operacion=idem_transferencia, estado=200)["id"]
    transferir(referidor, email, 1999, operacion=idem_transferencia, estado=409)
    assert referidor.saldo() == saldo_ref - 2000 and usuario.saldo() == 2000
    assert any(item["tipo"] == "recepcion" and item["referencia"] == envio["id"] for item in usuario.pedir("/api/movimientos")["movimientos"])

    idem_ejecucion = uuid4().hex
    with ThreadPoolExecutor(max_workers=2) as hilos:
        solicitudes = [
            hilos.submit(Cliente(base).post, endpoint, prompt, (202, 200), clave=clave, operacion=idem_ejecucion)
            for _ in range(2)
        ]
        ids = [solicitud.result()["ejecucion"]["id"] for solicitud in solicitudes]
    assert ids[0] == ids[1]
    desde_web = usuario.post(endpoint_web, prompt, 200, clave=clave, operacion=idem_ejecucion)
    assert desde_web["ejecucion"]["id"] == ids[0]
    ejecucion = esperar(lambda: completada(usuario, ids[0]), "la ejecución manual")
    assert ejecucion["estado"] == "completada" and prompt["prompt"] in ejecucion["resultado"]
    assert usuario.saldo() == 1875
    referidor.pedir(f"/api/ejecuciones/{ids[0]}", 404)
    api.pedir(f"/api/v1/ejecuciones/{ids[0]}", clave=clave)
    print("OK transferencias idempotentes, ejecución por clave, concurrencia e historial privado", flush=True)

    r = usuario.post(
        "/api/programaciones",
        {"agente_id": agente, "tipo": "recurrente", "intervalo_segundos": 5, "prompt": "Mensaje de ejecución recurrente"},
        201,
    )["id"]
    recurrentes = esperar(lambda: terminadas(usuario, r, 1), "la ejecución recurrente")
    assert recurrentes[0]["origen"] == "recurrente"
    usuario.pedir(f"/api/programaciones/{r}", cuerpo={"activa": False}, metodo="PATCH")
    assert next(item for item in usuario.pedir("/api/programaciones")["programaciones"] if item["id"] == r)["activa"] == 0

    umbral = usuario.saldo() + 5
    c = usuario.post(
        "/api/programaciones",
        {"agente_id": agente, "tipo": "condicional", "umbral_centavos": umbral, "prompt": "Mensaje de ejecución por saldo"},
        201,
    )["id"]
    time.sleep(2.2)
    assert not ejecuciones_programa(usuario, c)
    transferir(referidor, email, 500)
    esperar(lambda: terminadas(usuario, c, 1), "el primer cruce del umbral")
    time.sleep(2.2)
    assert len(ejecuciones_programa(usuario, c)) == 1
    transferir(usuario, "empresa1@marketplace.test", usuario.saldo() - umbral + 10)
    time.sleep(2.2)
    transferir(referidor, email, 300)
    esperar(lambda: terminadas(usuario, c, 2), "el disparo después de rearmar el umbral")
    usuario.pedir(f"/api/programaciones/{c}", cuerpo={"activa": False}, metodo="PATCH")

    usuario.post("/api/auth/clave")
    api.pedir(f"/api/v1/ejecuciones/{ids[0]}", 401, clave=clave)
    clave_nueva = clave_correo(buzon, email, clave)
    api.pedir(f"/api/v1/ejecuciones/{ids[0]}", clave=clave_nueva)
    usuario.post("/api/auth/salir")
    assert usuario.pedir("/api/auth/yo")["usuario"] is None
    print("OK programación recurrente, disparo por saldo sin duplicados, rotación y cierre de sesión", flush=True)

    def aprobacion_robot():
        eventos = admin.pedir("/api/admin/eventos")["eventos"]
        return any(evento["accion"] == "cuenta_aprobada_robot" for evento in eventos) and mensaje(
            buzon, correo_robot, "Acceso a AI Agent Marketplace"
        )

    esperar(aprobacion_robot, "la aprobación periódica del robot", segundos=75)
    Cliente(base).ingresar(correo_robot, password)
    print("OK aprobación real por el robot C++ y entrega de la clave", flush=True)


def validar_fallo(base, buzon, config):
    usuario = Cliente(base)
    usuario.ingresar("empresa2@marketplace.test", config["SEED_PASSWORD"])
    clave = clave_correo(buzon, "empresa2@marketplace.test")
    saldo = usuario.saldo()
    agente = next(item for item in Cliente(base).pedir("/api/catalogo")["agentes"] if item["slug_prueba"] == "eco-mensajes")
    solicitud = Cliente(base).post(
        f"/api/v1/agentes/{agente['id']}/ejecutar", {"prompt": "Validación de recuperación del proveedor"},
        202, clave=clave,
    )
    resultado = esperar(lambda: completada(usuario, solicitud["ejecucion"]["id"]), "la liberación de crédito al fallar el simulador")
    assert resultado["estado"] == "fallida" and usuario.saldo() == saldo
    print("OK caída del proveedor y liberación del saldo reservado", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fallo-proveedor", action="store_true", help="comprueba la recuperación con el simulador detenido")
    args = parser.parse_args()
    config = configuracion()
    base = "http://127.0.0.1:" + os.environ.get("WEB_PORT", config.get("WEB_PORT", "8080"))
    buzon = Cliente("http://127.0.0.1:" + os.environ.get("MAILPIT_PORT", config.get("MAILPIT_PORT", "8025")))
    Cliente(base).pedir("/api/salud")
    (validar_fallo if args.fallo_proveedor else validar)(base, buzon, config)


if __name__ == "__main__":
    main()
