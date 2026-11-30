"""Configuración de la instalación local y del proveedor autorizado."""
from datetime import timedelta
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.fernet import Fernet

RAIZ = Path(__file__).resolve().parents[2]


def cargar_caso() -> dict:
    if os.environ.get("CASO", "marketplace") != "marketplace":
        raise ValueError("Esta entrega corresponde al caso marketplace.")
    return json.loads((RAIZ / "casos" / "marketplace" / "caso.json").read_text(encoding="utf-8"))


def secreto(nombre: str, minimo: int = 32) -> str:
    valor = os.environ.get(nombre, "")
    if len(valor) < minimo:
        raise ValueError(f"Configure {nombre} con scripts/configurar.py.")
    return valor


def entero_entorno(nombre: str, defecto: int, minimo: int, maximo: int) -> int:
    valor = int(os.environ.get(nombre, str(defecto)))
    if not minimo <= valor <= maximo:
        raise ValueError(f"{nombre} debe estar entre {minimo} y {maximo}.")
    return valor


def cargar_configuracion() -> dict:
    caso = cargar_caso()
    simulador = caso["api_externa"]["url_simulador"]
    proveedor = os.environ.get("EXTERNAL_API_BASE_URL", "").strip().rstrip("/") or simulador
    if proveedor not in {simulador, "https://openrouter.ai/api/v1"}:
        raise ValueError("La URL de proveedor debe ser la del simulador o la API oficial de OpenRouter.")
    puerto_web = entero_entorno("WEB_PORT", 8080, 1, 65535)
    origen = urlsplit(os.environ.get("MARKETPLACE_ORIGEN", "").strip() or f"http://127.0.0.1:{puerto_web}")
    if (origen.scheme not in {"http", "https"} or not origen.hostname or origen.username is not None
            or origen.path not in {"", "/"} or origen.query or origen.fragment or origen.port == 0
            or origen.hostname.rstrip(".") == "mailpit.localhost"):
        raise ValueError("MARKETPLACE_ORIGEN debe ser el origen público de Marketplace.")
    cookie_segura = os.environ.get("COOKIE_SECURA", "0")
    if cookie_segura not in {"0", "1"}:
        raise ValueError("COOKIE_SECURA debe ser 0 o 1.")
    if origen.scheme == "http" and origen.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("MARKETPLACE_ORIGEN requiere HTTPS fuera de loopback.")
    if origen.scheme == "https" and cookie_segura != "1":
        raise ValueError("MARKETPLACE_ORIGEN con HTTPS requiere COOKIE_SECURA=1.")
    hosts = {"localhost", "127.0.0.1", "[::1]", "backend", "web"}
    if origen.hostname != "::1":
        hosts.add(origen.hostname)
    cola_total = entero_entorno("COLA_MAX_TOTAL", 60, 2, 1000)
    programas_total = entero_entorno("PROGRAMACIONES_MAX_TOTAL", 300, 2, 10000)
    socket_db = os.environ.get("DB_SOCKET")
    return {
        "CASO": caso,
        "SECRET_KEY": secreto("SECRET_KEY"),
        "WORKER_TOKEN": secreto("WORKER_TOKEN"),
        "CIFRADOR_CORREO": Fernet(secreto("MAIL_ENCRYPTION_KEY").encode("ascii")),
        "SESSION_COOKIE_NAME": "marketplace_sesion",
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": cookie_segura == "1",
        "SESSION_REFRESH_EACH_REQUEST": False,
        "PERMANENT_SESSION_LIFETIME": timedelta(hours=4),
        "TRUSTED_HOSTS": sorted(hosts),
        "MARKETPLACE_ORIGEN": f"{origen.scheme}://{origen.netloc}",
        "CONFIRMACION_VIGENCIA_SEGUNDOS": entero_entorno("CONFIRMACION_VIGENCIA_SEGUNDOS", 1800, 60, 86400),
        "CLAVE_API_VIGENCIA_DIAS": entero_entorno("CLAVE_API_VIGENCIA_DIAS", 90, 1, 365),
        "MAX_CONTENT_LENGTH": 32 * 1024,
        "COLA_MAX_TOTAL": cola_total,
        "COLA_MAX_CUENTA": entero_entorno("COLA_MAX_CUENTA", 6, 1, cola_total - 1),
        "COLA_VIGENCIA_SEGUNDOS": entero_entorno("COLA_VIGENCIA_SEGUNDOS", 120, 5, 86400),
        "PROGRAMACIONES_MAX_TOTAL": programas_total,
        "PROGRAMACIONES_MAX_CUENTA": entero_entorno("PROGRAMACIONES_MAX_CUENTA", 12, 1, programas_total - 1),
        "DB": {
            "host": os.environ.get("DB_HOST", "db"),
            "port": int(os.environ.get("DB_PORT", "3306")),
            "user": os.environ.get("DB_USER", "marketplace_operacion"),
            "password": secreto("DB_PASSWORD", 16),
            "database": os.environ.get("MYSQL_DATABASE", "app"),
            "connection_timeout": 5,
            "charset": "utf8mb4",
            "time_zone": "+00:00",
            **({"unix_socket": socket_db} if socket_db else {}),
        },
        "SMTP_HOST": os.environ.get("SMTP_HOST", "mailpit"),
        "SMTP_PORT": int(os.environ.get("SMTP_PORT", "1025")),
        "MAIL_FROM": "no-responder@marketplace.test",
        "EXTERNAL_API_BASE_URL": proveedor,
        "EXTERNAL_API_KEY": os.environ.get("EXTERNAL_API_KEY", "simulada"),
    }
