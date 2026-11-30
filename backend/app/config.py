"""Configuración de la instalación local y del proveedor autorizado."""
from datetime import timedelta
import json
import os
from pathlib import Path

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


def cargar_configuracion() -> dict:
    caso = cargar_caso()
    simulador = caso["api_externa"]["url_simulador"]
    proveedor = os.environ.get("EXTERNAL_API_BASE_URL", "").strip().rstrip("/") or simulador
    if proveedor not in {simulador, "https://openrouter.ai/api/v1"}:
        raise ValueError("La URL de proveedor debe ser la del simulador o la API oficial de OpenRouter.")
    return {
        "CASO": caso,
        "SECRET_KEY": secreto("SECRET_KEY"),
        "WORKER_TOKEN": secreto("WORKER_TOKEN"),
        "CIFRADOR_CORREO": Fernet(secreto("MAIL_ENCRYPTION_KEY").encode("ascii")),
        "SESSION_COOKIE_NAME": "marketplace_sesion",
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": os.environ.get("COOKIE_SECURA") == "1",
        "SESSION_REFRESH_EACH_REQUEST": False,
        "PERMANENT_SESSION_LIFETIME": timedelta(hours=4),
        "TRUSTED_HOSTS": ["localhost", "127.0.0.1", "[::1]", "backend", "web"],
        "MAX_CONTENT_LENGTH": 32 * 1024,
        "DB": {
            "host": os.environ.get("DB_HOST", "db"),
            "port": int(os.environ.get("DB_PORT", "3306")),
            "user": os.environ.get("DB_USER", "marketplace"),
            "password": secreto("DB_PASSWORD", 16),
            "database": os.environ.get("MYSQL_DATABASE", "app"),
            "connection_timeout": 5,
            "charset": "utf8mb4",
            "time_zone": "+00:00",
        },
        "SMTP_HOST": os.environ.get("SMTP_HOST", "mailpit"),
        "SMTP_PORT": int(os.environ.get("SMTP_PORT", "1025")),
        "MAILPIT_PORT": int(os.environ.get("MAILPIT_PORT", "8025")),
        "MAIL_FROM": "no-responder@marketplace.test",
        "EXTERNAL_API_BASE_URL": proveedor,
        "EXTERNAL_API_KEY": os.environ.get("EXTERNAL_API_KEY", "simulada"),
    }
