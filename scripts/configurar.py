"""Crea la configuración local con secretos distintos por instalación."""
from base64 import urlsafe_b64encode
from pathlib import Path
import os
import secrets


def main():
    raiz = Path(__file__).resolve().parents[1]
    destino = raiz / ".env"
    valores = {
        "SECRET_KEY": secrets.token_hex(32),
        "MAIL_ENCRYPTION_KEY": urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        "WORKER_TOKEN": secrets.token_hex(32),
        "MYSQL_ROOT_PASSWORD": secrets.token_urlsafe(32),
        "MYSQL_PASSWORD": secrets.token_urlsafe(32),
        "ADMIN_PASSWORD": secrets.token_urlsafe(16),
        "SEED_PASSWORD": secrets.token_urlsafe(16),
    }
    lineas = (raiz / ".env.example").read_text(encoding="utf-8").splitlines()
    contenido = "\n".join(
        (linea + valores[linea[:-1]]) if linea.endswith("=") and linea[:-1] in valores else linea
        for linea in lineas
    ) + "\n"
    try:
        descriptor = os.open(destino, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        print("Se usará el .env existente.")
        return
    with os.fdopen(descriptor, "w", encoding="utf-8") as archivo:
        archivo.write(contenido)
    print("Configuración creada. Las contraseñas de prueba están en .env.")


if __name__ == "__main__":
    main()
